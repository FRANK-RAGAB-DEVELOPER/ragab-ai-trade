from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.services.automation_engine import AutomationEngine
from app.api.v1.routes.automation import StartJobRequest


def make_engine():
    return AutomationEngine(
        session_factory=None,
        paper_market_data=SimpleNamespace(),
    )


def test_add_job_normalizes_symbol_and_timeframe():
    engine = make_engine()
    account_id = uuid4()

    key = engine.add_job(
        trading_account_id=account_id,
        symbol=" xauusd ",
        timeframe=" M15 ",
    )

    job = engine.jobs[key]

    assert job.symbol == "XAUUSD"
    assert job.timeframe == "M15"


def test_add_job_rejects_duplicate_without_replacing_original():
    engine = make_engine()
    account_id = uuid4()

    key = engine.add_job(
        trading_account_id=account_id,
        symbol="XAUUSD",
        timeframe="M15",
        period=20,
    )

    original_job = engine.jobs[key]

    with pytest.raises(ValueError, match="already exists"):
        engine.add_job(
            trading_account_id=account_id,
            symbol=" xauusd ",
            timeframe="M15",
            period=50,
        )

    assert engine.jobs[key] is original_job
    assert engine.jobs[key].period == 20


@pytest.mark.parametrize("timeframe", ["M1", "M5", "M15", "M30", "H1", "H4", "D1", "15M", "1H"])
def test_add_job_accepts_supported_timeframes(timeframe):
    engine = make_engine()

    key = engine.add_job(
        trading_account_id=uuid4(),
        symbol="XAUUSD",
        timeframe=timeframe,
    )

    assert engine.jobs[key].timeframe == timeframe


@pytest.mark.parametrize("timeframe", ["M2", "H2", "W1", "INVALID", ""])
def test_add_job_rejects_unsupported_timeframes(timeframe):
    engine = make_engine()

    with pytest.raises(ValueError, match="Unsupported timeframe"):
        engine.add_job(
            trading_account_id=uuid4(),
            symbol="XAUUSD",
            timeframe=timeframe,
        )

    assert engine.jobs == {}


@pytest.mark.parametrize("timeframe", ["M1", "M5", "M15", "M30", "H1", "H4", "D1", "15M", "1H"])
def test_start_job_request_accepts_supported_timeframes(timeframe):
    payload = StartJobRequest(
        trading_account_id=uuid4(),
        symbol="XAUUSD",
        timeframe=timeframe,
    )

    assert payload.timeframe == timeframe


def test_start_job_request_normalizes_lowercase_timeframe():
    payload = StartJobRequest(
        trading_account_id=uuid4(),
        symbol="XAUUSD",
        timeframe="m15",
    )

    assert payload.timeframe == "M15"


@pytest.mark.parametrize("timeframe", ["M2", "H2", "W1", "INVALID"])
def test_start_job_request_rejects_unsupported_timeframes(timeframe):
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        StartJobRequest(
            trading_account_id=uuid4(),
            symbol="XAUUSD",
            timeframe=timeframe,
        )


def test_add_job_rejects_duplicate_timeframe_aliases():
    engine = make_engine()
    account_id = uuid4()

    engine.add_job(
        trading_account_id=account_id,
        symbol="XAUUSD",
        timeframe="M15",
    )

    with pytest.raises(ValueError, match="already exists"):
        engine.add_job(
            trading_account_id=account_id,
            symbol="XAUUSD",
            timeframe="15M",
        )

    assert len(engine.jobs) == 1


@pytest.mark.parametrize("symbol", ["", " ", "X", "XAU/USD!", "A" * 31])
def test_add_job_rejects_invalid_symbols(symbol):
    engine = make_engine()

    with pytest.raises(ValueError, match="Invalid symbol"):
        engine.add_job(
            trading_account_id=uuid4(),
            symbol=symbol,
        )

    assert engine.jobs == {}


@pytest.mark.parametrize("period", [0, -1, 201, 1.5, True])
def test_add_job_rejects_invalid_periods(period):
    engine = make_engine()

    with pytest.raises(ValueError, match="Period"):
        engine.add_job(
            trading_account_id=uuid4(),
            symbol="XAUUSD",
            period=period,
        )

    assert engine.jobs == {}


@pytest.mark.parametrize("interval", [0, 59, 3601, -300, 1.5, True])
def test_add_job_rejects_invalid_intervals(interval):
    engine = make_engine()

    with pytest.raises(ValueError, match="interval_seconds"):
        engine.add_job(
            trading_account_id=uuid4(),
            symbol="XAUUSD",
            interval_seconds=interval,
        )

    assert engine.jobs == {}
