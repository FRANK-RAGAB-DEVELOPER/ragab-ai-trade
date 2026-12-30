import hmac
import httpx
import re
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.analyzer import analyze_market_history
from app.services.timeframes import normalize_timeframe
from app.api.v1.dependencies import get_current_user
from app.db.session import get_db
from app.core.config import settings
from app.models.trading_account import TradingAccount
from app.models.user import User
from app.services.ai_trading import (
    run_ai_paper_trade,
    run_ai_market_driven_paper_trade,
    analyze_ai_market_signal,
)
from app.services.automation_engine import AutomationEngine

router = APIRouter()


class MarketPriceRequest(BaseModel):
    symbol: str = Field(min_length=2, max_length=30)
    bid: Decimal = Field(gt=0)
    ask: Decimal = Field(gt=0)


class MarketDrivenAutomationRequest(BaseModel):
    trading_account_id: UUID
    symbol: str = Field(min_length=2, max_length=30)
    timeframe: str = Field(default="15m", min_length=1, max_length=10)
    period: int = Field(default=20, gt=0, le=200)
    quantity: Decimal | None = Field(default=None, gt=0)
    stop_loss: Decimal | None = Field(default=None, gt=0)


class AutomationRequest(BaseModel):
    trading_account_id: UUID
    symbol: str = Field(min_length=2, max_length=30)
    timeframe: str = Field(min_length=1, max_length=10)
    price: Decimal = Field(gt=0)
    moving_average: Decimal = Field(gt=0)
    quantity: Decimal | None = Field(default=None, gt=0)
    stop_loss: Decimal | None = Field(default=None, gt=0)


class StartJobRequest(BaseModel):
    trading_account_id: UUID
    symbol: str = Field(min_length=2, max_length=30)
    timeframe: str = Field(default="15m", min_length=1, max_length=10)
    period: int = Field(default=20, gt=0, le=200)
    interval_seconds: int = Field(default=300, ge=60, le=3600)

    @field_validator("timeframe")
    @classmethod
    def validate_timeframe(cls, value: str) -> str:
        normalize_timeframe(value)
        return value.strip().upper()


@router.post("/run")
async def run_automation(
    payload: AutomationRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(TradingAccount).where(
            TradingAccount.id == payload.trading_account_id,
            TradingAccount.user_id == current_user.id,
            TradingAccount.is_active.is_(True),
            TradingAccount.mode == "paper",
        )
    )

    account = result.scalar_one_or_none()

    if not account:
        raise HTTPException(status_code=404, detail="Paper trading account not found")

    try:
        automation = await run_ai_paper_trade(
            db=db,
            account=account,
            symbol=payload.symbol,
            timeframe=payload.timeframe,
            price=payload.price,
            moving_average=payload.moving_average,
            quantity=payload.quantity,
            stop_loss=payload.stop_loss,
        )
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc))

    return {
        "signal": automation.signal,
        "confidence": automation.confidence,
        "reason": automation.reason,
        "order_id": automation.order_id,
        "status": automation.status,
        "quantity": str(automation.quantity) if automation.quantity else None,
        "stop_loss": str(automation.stop_loss) if automation.stop_loss else None,
        "execution": "paper_only",
    }


@router.post("/market-price")
async def set_market_price(
    payload: MarketPriceRequest,
    request: Request,
    market_data_key: str | None = Header(default=None, alias="X-Market-Data-Key"),
):
    configured_key = settings.market_data_ingest_key

    if not configured_key:
        raise HTTPException(
            status_code=503,
            detail="Market-data ingestion is not configured",
        )

    if not market_data_key or not hmac.compare_digest(
        market_data_key,
        configured_key,
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid market-data ingestion key",
        )

    provider = request.app.state.paper_market_data

    provider.set_price(
        symbol=payload.symbol,
        bid=payload.bid,
        ask=payload.ask,
    )

    return {
        "symbol": payload.symbol.upper(),
        "bid": str(payload.bid),
        "ask": str(payload.ask),
        "execution": "paper_only",
    }


@router.post("/market-signal")
async def get_market_signal(
    payload: MarketDrivenAutomationRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(TradingAccount).where(
            TradingAccount.id == payload.trading_account_id,
            TradingAccount.user_id == current_user.id,
            TradingAccount.is_active.is_(True),
            TradingAccount.mode == "paper",
        )
    )
    account = result.scalar_one_or_none()

    if not account:
        raise HTTPException(
            status_code=404,
            detail="Paper trading account not found",
        )

    provider = request.app.state.paper_market_data

    try:
        analysis = await analyze_ai_market_signal(
            provider=provider,
            symbol=payload.symbol,
            timeframe=payload.timeframe,
            period=payload.period,
        )
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc))

    return {
        "signal": analysis.signal,
        "confidence": analysis.confidence,
        "reason": analysis.reason,
        "rsi": analysis.rsi,
        "trend": analysis.trend,
        "volatility": analysis.volatility,
        "execution": "paper_only",
    }


@router.post("/market-run")
async def run_market_driven_automation(
    payload: MarketDrivenAutomationRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(TradingAccount).where(
            TradingAccount.id == payload.trading_account_id,
            TradingAccount.user_id == current_user.id,
            TradingAccount.is_active.is_(True),
            TradingAccount.mode == "paper",
        )
    )

    account = result.scalar_one_or_none()

    if not account:
        raise HTTPException(status_code=404, detail="Paper trading account not found")

    provider = request.app.state.paper_market_data

    try:
        automation = await run_ai_market_driven_paper_trade(
            db=db,
            account=account,
            provider=provider,
            symbol=payload.symbol,
            timeframe=payload.timeframe,
            period=payload.period,
            quantity=payload.quantity,
            stop_loss=payload.stop_loss,
        )
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc))

    return {
        "signal": automation.signal,
        "confidence": automation.confidence,
        "reason": automation.reason,
        "order_id": automation.order_id,
        "status": automation.status,
        "quantity": str(automation.quantity) if automation.quantity else None,
        "stop_loss": str(automation.stop_loss) if automation.stop_loss else None,
        "rsi": automation.rsi,
        "trend": automation.trend,
        "execution": "paper_only",
    }




# ---------- Read-only Market Monitor ----------

@router.get("/market-monitor/{symbol}")
async def get_market_monitor(
    symbol: str,
    request: Request,
    timeframe: str = Query(default="15m", min_length=1, max_length=10),
    period: int = Query(default=20, ge=15, le=200),
    current_user: User = Depends(get_current_user),
):
    """Fetch market candles and analyze them without executing trades."""

    candle_provider = getattr(
        request.app.state,
        "candle_data_provider",
        None,
    )

    if candle_provider is None:
        raise HTTPException(
            status_code=503,
            detail="Twelve Data market provider is not configured",
        )

    normalized_symbol = symbol.strip().upper()

    if (
        not normalized_symbol
        or len(normalized_symbol) > 30
        or re.fullmatch(r"[A-Z0-9]+(?:[/._-][A-Z0-9]+)*", normalized_symbol) is None
    ):
        raise HTTPException(status_code=422, detail="Invalid symbol")

    try:
        normalize_timeframe(timeframe)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    try:
        candles = await candle_provider.get_candles(
            symbol=normalized_symbol,
            timeframe=timeframe,
            limit=max(period, 20),
        )

        if len(candles) < max(period, 15):
            raise HTTPException(
                status_code=502,
                detail="Not enough market candles for analysis",
            )

        analysis = analyze_market_history(
            symbol=normalized_symbol,
            timeframe=timeframe,
            prices=[candle.close for candle in candles],
            period=period,
        )

    except HTTPException:
        raise
    except (httpx.HTTPError, ValueError):
        raise HTTPException(
            status_code=502,
            detail="Market data retrieval or analysis failed",
        )
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unexpected internal market monitor failure",
        )

    latest = candles[-1]

    return {
        "symbol": normalized_symbol,
        "timeframe": timeframe,
        "source": "Twelve Data",
        "execution": "read_only",
        "latest": {
            "timestamp": latest.timestamp.isoformat(),
            "open": str(latest.open),
            "high": str(latest.high),
            "low": str(latest.low),
            "close": str(latest.close),
        },
        "analysis": {
            "signal": analysis.signal,
            "confidence": analysis.confidence,
            "reason": analysis.reason,
            "rsi": analysis.rsi,
            "trend": analysis.trend,
            "volatility": analysis.volatility,
        },
        "candles": [
            {
                "timestamp": candle.timestamp.isoformat(),
                "open": str(candle.open),
                "high": str(candle.high),
                "low": str(candle.low),
                "close": str(candle.close),
            }
            for candle in candles[-50:]
        ],
    }

# ---------- Continuous Automation Control ----------

@router.post("/jobs/start")
async def start_automation_job(
    payload: StartJobRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(TradingAccount).where(
            TradingAccount.id == payload.trading_account_id,
            TradingAccount.user_id == current_user.id,
            TradingAccount.is_active.is_(True),
            TradingAccount.mode == "paper",
        )
    )
    account = result.scalar_one_or_none()
    if not account:
        raise HTTPException(status_code=404, detail="Paper trading account not found")

    engine: AutomationEngine = request.app.state.automation_engine
    try:
        key = engine.add_job(
            trading_account_id=payload.trading_account_id,
            symbol=payload.symbol,
            timeframe=payload.timeframe,
            period=payload.period,
            interval_seconds=payload.interval_seconds,
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    return {"status": "started", "job_key": key}


async def _get_owned_job(
    job_key: str,
    engine: AutomationEngine,
    db: AsyncSession,
    current_user: User,
):
    job = engine.jobs.get(job_key)

    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    result = await db.execute(
        select(TradingAccount.id).where(
            TradingAccount.id == job.trading_account_id,
            TradingAccount.user_id == current_user.id,
        )
    )
    account_id = result.scalar_one_or_none()

    if account_id is None:
        raise HTTPException(status_code=404, detail="Job not found")

    return job


@router.get("/jobs")
async def list_automation_jobs(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(TradingAccount.id).where(
            TradingAccount.user_id == current_user.id,
        )
    )
    owned_account_ids = {str(account_id) for account_id in result.scalars().all()}

    engine: AutomationEngine = request.app.state.automation_engine

    jobs = [
        job for job in engine.list_jobs()
        if str(job["trading_account_id"]) in owned_account_ids
    ]

    return {"jobs": jobs}


@router.post("/jobs/{job_key}/stop")
async def stop_automation_job(
    job_key: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    engine: AutomationEngine = request.app.state.automation_engine

    await _get_owned_job(job_key, engine, db, current_user)

    ok = engine.disable_job(job_key)
    if not ok:
        raise HTTPException(status_code=404, detail="Job not found")

    return {"status": "stopped", "job_key": job_key}


@router.post("/jobs/{job_key}/enable")
async def enable_automation_job(
    job_key: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    engine: AutomationEngine = request.app.state.automation_engine

    await _get_owned_job(job_key, engine, db, current_user)

    ok = engine.enable_job(job_key)
    if not ok:
        raise HTTPException(status_code=404, detail="Job not found")

    return {"status": "enabled", "job_key": job_key}


@router.delete("/jobs/{job_key}")
async def delete_automation_job(
    job_key: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    engine: AutomationEngine = request.app.state.automation_engine

    await _get_owned_job(job_key, engine, db, current_user)

    ok = engine.remove_job(job_key)
    if not ok:
        raise HTTPException(status_code=404, detail="Job not found")

    return {"status": "deleted", "job_key": job_key}
