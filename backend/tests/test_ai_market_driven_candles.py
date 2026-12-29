from decimal import Decimal
from types import SimpleNamespace

import pytest

import app.services.ai_trading as ai_trading


class FakePriceProvider:
    async def get_price(self, symbol):
        return SimpleNamespace(mid=Decimal("3400"))


class FakeCandleProvider:
    async def get_candles(self, symbol, timeframe, limit):
        return [
            SimpleNamespace(close=Decimal("3400"))
            for _ in range(10)
        ]


async def test_rejects_insufficient_twelve_data_candles(monkeypatch):
    def unexpected_analysis(**kwargs):
        raise AssertionError("Analysis must not run with insufficient candles")

    async def unexpected_execution(**kwargs):
        raise AssertionError("Paper execution must not run")

    monkeypatch.setattr(
        ai_trading,
        "analyze_market_history",
        unexpected_analysis,
    )
    monkeypatch.setattr(
        ai_trading,
        "_execute_ai_analysis",
        unexpected_execution,
    )

    with pytest.raises(
        ValueError,
        match="Insufficient Twelve Data candles",
    ):
        await ai_trading.run_ai_market_driven_paper_trade(
            db=None,
            account=None,
            provider=FakePriceProvider(),
            symbol="XAUUSD",
            timeframe="M15",
            period=20,
            candle_provider=FakeCandleProvider(),
        )


async def test_uses_latest_twelve_data_candle_close_for_execution(monkeypatch):
    captured = {}

    class SufficientCandleProvider:
        async def get_candles(self, symbol, timeframe, limit):
            return [
                SimpleNamespace(close=Decimal(str(3400 + i)))
                for i in range(15)
            ]

    def fake_analysis(**kwargs):
        return SimpleNamespace(
            signal="HOLD",
            confidence=0.90,
            reason="Test analysis",
            rsi=50,
            trend="SIDEWAYS",
        )

    async def fake_execution(**kwargs):
        captured["price"] = kwargs["price"]
        return SimpleNamespace(status="test_complete")

    monkeypatch.setattr(
        ai_trading,
        "analyze_market_history",
        fake_analysis,
    )
    monkeypatch.setattr(
        ai_trading,
        "_execute_ai_analysis",
        fake_execution,
    )

    await ai_trading.run_ai_market_driven_paper_trade(
        db=None,
        account=None,
        provider=FakePriceProvider(),
        symbol="XAUUSD",
        timeframe="M15",
        period=3,
        candle_provider=SufficientCandleProvider(),
    )

    assert captured["price"] == Decimal("3414")
