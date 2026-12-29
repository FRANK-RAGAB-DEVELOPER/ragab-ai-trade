import asyncio
from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.api.v1.routes import automation as automation_routes


class FakeCandleProvider:
    def __init__(self, candles):
        self.candles = candles
        self.calls = []

    async def get_candles(self, symbol, timeframe, limit):
        self.calls.append({
            "symbol": symbol,
            "timeframe": timeframe,
            "limit": limit,
        })
        return self.candles


def make_candles(count=20):
    candles = []

    for i in range(count):
        price = Decimal("3400") + Decimal(i)

        candles.append(
            SimpleNamespace(
                timestamp=datetime(
                    2026, 12, 26, 0, i, tzinfo=timezone.utc
                ),
                open=price - Decimal("1"),
                high=price + Decimal("2"),
                low=price - Decimal("2"),
                close=price,
            )
        )

    return candles


def make_request(provider):
    return SimpleNamespace(
        app=SimpleNamespace(
            state=SimpleNamespace(candle_data_provider=provider)
        )
    )


def test_market_monitor_returns_read_only_analysis(monkeypatch):
    candles = make_candles()
    provider = FakeCandleProvider(candles)

    fake_analysis = SimpleNamespace(
        signal="BUY",
        confidence=0.85,
        reason="Test analysis",
        rsi=62.5,
        trend="UP",
        volatility="LOW",
    )

    monkeypatch.setattr(
        automation_routes,
        "analyze_market_history",
        lambda **kwargs: fake_analysis,
    )

    result = asyncio.run(
        automation_routes.get_market_monitor(
            "XAUUSD",
            make_request(provider),
            timeframe="15m",
            period=20,
            current_user=SimpleNamespace(),
        )
    )

    assert result["symbol"] == "XAUUSD"
    assert result["timeframe"] == "15m"
    assert result["source"] == "Twelve Data"
    assert result["execution"] == "read_only"

    assert result["analysis"]["signal"] == "BUY"
    assert result["analysis"]["confidence"] == 0.85
    assert result["analysis"]["trend"] == "UP"

    assert len(result["candles"]) == 20
    assert result["latest"]["close"] == "3419"

    assert provider.calls == [{
        "symbol": "XAUUSD",
        "timeframe": "15m",
        "limit": 20,
    }]


def test_market_monitor_rejects_missing_provider():
    request = make_request(None)

    with pytest.raises(Exception) as exc:
        asyncio.run(
            automation_routes.get_market_monitor(
                "XAUUSD",
                request,
                timeframe="15m",
                period=20,
                current_user=SimpleNamespace(),
            )
        )

    assert getattr(exc.value, "status_code", None) == 503


def test_market_monitor_rejects_insufficient_candles(monkeypatch):
    provider = FakeCandleProvider(make_candles(10))

    monkeypatch.setattr(
        automation_routes,
        "analyze_market_history",
        lambda **kwargs: pytest.fail(
            "Analysis should not run with insufficient candles"
        ),
    )

    with pytest.raises(Exception) as exc:
        asyncio.run(
            automation_routes.get_market_monitor(
                "XAUUSD",
                make_request(provider),
                timeframe="15m",
                period=20,
                current_user=SimpleNamespace(),
            )
        )

    assert getattr(exc.value, "status_code", None) == 502


def test_market_monitor_rejects_invalid_symbol_before_provider_call():
    provider = FakeCandleProvider(make_candles())

    with pytest.raises(Exception) as exc:
        asyncio.run(
            automation_routes.get_market_monitor(
                "XAUUSD<script>",
                make_request(provider),
                timeframe="15m",
                period=20,
                current_user=SimpleNamespace(),
            )
        )

    assert getattr(exc.value, "status_code", None) == 422
    assert provider.calls == []


def test_market_monitor_rejects_unsupported_timeframe_before_provider_call():
    provider = FakeCandleProvider(make_candles())

    with pytest.raises(Exception) as exc:
        asyncio.run(
            automation_routes.get_market_monitor(
                "XAUUSD",
                make_request(provider),
                timeframe="M2",
                period=20,
                current_user=SimpleNamespace(),
            )
        )

    assert getattr(exc.value, "status_code", None) == 422
    assert provider.calls == []
