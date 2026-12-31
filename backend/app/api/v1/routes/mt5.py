from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.dependencies import get_current_user
from app.api.v1.mt5_dependencies import get_authenticated_mt5_terminal
from app.core.security import (
    generate_mt5_terminal_token,
    hash_mt5_terminal_token,
)
from app.db.session import get_db
from app.models.mt5_terminal import MT5Terminal
from app.models.trading_account import TradingAccount
from app.models.user import User
from app.schemas.mt5_terminal import (
    MT5TerminalCreate,
    MT5TerminalCreated,
    MT5TerminalResponse,
    MT5TerminalStatusReport,
    MT5TerminalMonitoringResponse,
)

router = APIRouter()


@router.post(
    "/register",
    response_model=MT5TerminalCreated,
    status_code=status.HTTP_201_CREATED,
)
async def register_mt5_terminal(
    payload: MT5TerminalCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(TradingAccount).where(
            TradingAccount.id == payload.trading_account_id,
            TradingAccount.user_id == current_user.id,
            TradingAccount.is_active.is_(True),
        )
    )
    account = result.scalar_one_or_none()

    if account is None:
        raise HTTPException(
            status_code=404,
            detail="Active trading account not found",
        )

    if account.mode != "paper":
        raise HTTPException(
            status_code=403,
            detail="Only paper accounts can be registered at this stage",
        )

    token = generate_mt5_terminal_token()

    terminal = MT5Terminal(
        user_id=current_user.id,
        trading_account_id=account.id,
        terminal_name=payload.terminal_name.strip(),
        broker_name=payload.broker_name,
        broker_account_id=payload.broker_account_id,
        token_hash=hash_mt5_terminal_token(token),
        is_active=True,
        is_revoked=False,
    )

    db.add(terminal)
    await db.commit()
    await db.refresh(terminal)

    terminal_data = MT5TerminalResponse.model_validate(terminal).model_dump()
    return MT5TerminalCreated(**terminal_data, access_token=token)


@router.get(
    "/terminals",
    response_model=list[MT5TerminalResponse],
)
async def list_mt5_terminals(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(MT5Terminal)
        .where(MT5Terminal.user_id == current_user.id)
        .order_by(MT5Terminal.created_at.desc())
    )
    return result.scalars().all()


@router.post("/terminals/{terminal_id}/revoke")
async def revoke_mt5_terminal(
    terminal_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(MT5Terminal).where(
            MT5Terminal.id == terminal_id,
            MT5Terminal.user_id == current_user.id,
        )
    )
    terminal = result.scalar_one_or_none()

    if terminal is None:
        raise HTTPException(status_code=404, detail="Terminal not found")

    terminal.is_active = False
    terminal.is_revoked = True

    await db.commit()

    return {
        "message": "MT5 terminal revoked",
        "terminal_id": str(terminal.id),
    }


@router.post("/heartbeat")
async def mt5_heartbeat(
    terminal: MT5Terminal = Depends(get_authenticated_mt5_terminal),
):
    return {
        "terminal_id": str(terminal.id),
        "terminal_name": terminal.terminal_name,
        "last_seen_at": datetime.now(timezone.utc),
        "authenticated": True,
        "execution_enabled": False,
    }


@router.post("/status")
async def report_mt5_terminal_status(
    payload: MT5TerminalStatusReport,
    db: AsyncSession = Depends(get_db),
    terminal: MT5Terminal = Depends(get_authenticated_mt5_terminal),
):
    terminal.connection_status = payload.connection_status
    terminal.account_trade_mode = payload.account_trade_mode
    terminal.broker_server = payload.broker_server
    terminal.account_currency = payload.account_currency
    terminal.account_balance = payload.account_balance
    terminal.account_equity = payload.account_equity
    terminal.account_margin = payload.account_margin
    terminal.account_free_margin = payload.account_free_margin
    terminal.terminal_version = payload.terminal_version
    terminal.status_reported_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(terminal)

    return {
        "terminal_id": str(terminal.id),
        "connection_status": terminal.connection_status,
        "account_trade_mode": terminal.account_trade_mode,
        "broker_server": terminal.broker_server,
        "account_currency": terminal.account_currency,
        "account_balance": terminal.account_balance,
        "account_equity": terminal.account_equity,
        "account_margin": terminal.account_margin,
        "account_free_margin": terminal.account_free_margin,
        "terminal_version": terminal.terminal_version,
        "status_reported_at": terminal.status_reported_at,
        "authenticated": True,
        "execution_enabled": False,
    }


@router.get(
    "/terminals/status",
    response_model=list[MT5TerminalMonitoringResponse],
)
async def monitor_mt5_terminals(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(MT5Terminal)
        .where(MT5Terminal.user_id == current_user.id)
        .order_by(MT5Terminal.created_at.desc())
    )
    terminals = result.scalars().all()

    now = datetime.now(timezone.utc)
    monitored_terminals = []

    for terminal in terminals:
        if terminal.is_revoked or not terminal.is_active:
            monitoring_status = "revoked"
        elif terminal.last_seen_at is None:
            monitoring_status = "never_connected"
        else:
            last_seen_at = terminal.last_seen_at
            if last_seen_at.tzinfo is None:
                last_seen_at = last_seen_at.replace(tzinfo=timezone.utc)

            monitoring_status = (
                "connected"
                if now - last_seen_at <= timedelta(seconds=90)
                else "disconnected"
            )

        monitored_terminals.append(
            MT5TerminalMonitoringResponse(
                id=terminal.id,
                trading_account_id=terminal.trading_account_id,
                terminal_name=terminal.terminal_name,
                broker_name=terminal.broker_name,
                broker_account_id=terminal.broker_account_id,
                monitoring_status=monitoring_status,
                last_seen_at=terminal.last_seen_at,
                connection_status=terminal.connection_status,
                status_reported_at=terminal.status_reported_at,
                account_trade_mode=terminal.account_trade_mode,
                broker_server=terminal.broker_server,
                account_currency=terminal.account_currency,
                account_balance=terminal.account_balance,
                account_equity=terminal.account_equity,
                account_margin=terminal.account_margin,
                account_free_margin=terminal.account_free_margin,
                terminal_version=terminal.terminal_version,
                execution_enabled=False,
            )
        )

    return monitored_terminals
