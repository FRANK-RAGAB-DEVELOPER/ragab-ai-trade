from decimal import Decimal
from types import SimpleNamespace

import pytest

import app.ai.analyzer as analyzer


def mock_analysis(monkeypatch, signal="BUY", confidence=0.75,
                  rsi=50, trend="UP", volatility="LOW",
                  ema=Decimal("101"), sma=Decimal("100"),
                  current=Decimal("102")):
    monkeypatch.setattr(
        analyzer, "simple_moving_average", lambda *a, **k: sma
    )
    monkeypatch.setattr(
        analyzer, "exponential_moving_average", lambda *a, **k: ema
    )
    monkeypatch.setattr(
        analyzer, "relative_strength_index",
        lambda *a, **k: Decimal(str(rsi))
    )
    monkeypatch.setattr(
        analyzer, "detect_trend", lambda *a, **k: trend
    )
    monkeypatch.setattr(
        analyzer, "detect_volatility", lambda *a, **k: volatility
    )
    monkeypatch.setattr(
        analyzer, "detect_support_resistance",
        lambda *a, **k: "SUPPORT"
    )
    monkeypatch.setattr(
        analyzer, "analyze_multi_timeframe",
        lambda *a, **k: "UP"
    )
    monkeypatch.setattr(
        analyzer, "fuse_signals",
        lambda **kwargs: SimpleNamespace(
            signal=signal,
            confidence=confidence,
            reason="Mock fusion",
        )
    )

    return [Decimal(str(current))] * 20


def test_analyzer_buy_signal(monkeypatch):
    prices = mock_analysis(monkeypatch)
    result = analyzer.analyze_market_history("XAUUSD", "M5", prices)

    assert result.signal == "BUY"
    assert result.confidence == 0.83
    assert result.rsi == 50.0


def test_analyzer_sell_signal(monkeypatch):
    prices = mock_analysis(
        monkeypatch,
        signal="SELL",
        ema=Decimal("99"),
        sma=Decimal("100"),
        current=Decimal("98"),
    )
    result = analyzer.analyze_market_history("XAUUSD", "M5", prices)

    assert result.signal == "SELL"
    assert result.confidence == 0.83


def test_analyzer_blocks_overbought_buy(monkeypatch):
    prices = mock_analysis(monkeypatch, rsi=75)
    result = analyzer.analyze_market_history("XAUUSD", "M5", prices)

    assert result.signal == "HOLD"
    assert result.confidence == 0.45
    assert "blocked BUY" in result.reason


def test_analyzer_blocks_oversold_sell(monkeypatch):
    prices = mock_analysis(
        monkeypatch,
        signal="SELL",
        rsi=25,
        ema=Decimal("99"),
        sma=Decimal("100"),
        current=Decimal("98"),
    )
    result = analyzer.analyze_market_history("XAUUSD", "M5", prices)

    assert result.signal == "HOLD"
    assert result.confidence == 0.45
    assert "blocked SELL" in result.reason


def test_analyzer_rejects_low_confidence_signal(monkeypatch):
    prices = mock_analysis(monkeypatch, confidence=0.30)
    result = analyzer.analyze_market_history("XAUUSD", "M5", prices)

    assert result.signal == "HOLD"
    assert result.confidence == 0.38
    assert "forced HOLD" in result.reason


def test_analyzer_adds_supportive_rsi_confidence(monkeypatch):
    prices = mock_analysis(monkeypatch, rsi=32)
    result = analyzer.analyze_market_history("XAUUSD", "M5", prices)

    assert result.signal == "BUY"
    assert result.confidence == 0.95
    assert "RSI supportive" in result.reason


def test_analyzer_equal_moving_averages_no_bonus(monkeypatch):
    prices = mock_analysis(
        monkeypatch,
        ema=Decimal("100"),
        sma=Decimal("100"),
        current=Decimal("100"),
    )
    result = analyzer.analyze_market_history("XAUUSD", "M5", prices)

    assert result.signal == "BUY"
    assert result.confidence == 0.75


def test_analyzer_empty_prices():
    with pytest.raises(ValueError, match="cannot be empty"):
        analyzer.analyze_market_history("XAUUSD", "M5", [])


def test_analyzer_insufficient_prices():
    prices = [Decimal("100")] * 19

    with pytest.raises(ValueError, match="Need at least"):
        analyzer.analyze_market_history("XAUUSD", "M5", prices)


def test_analyzer_accepts_mid_price_objects(monkeypatch):
    prices = mock_analysis(monkeypatch)
    objects = [SimpleNamespace(mid=price) for price in prices]

    result = analyzer.analyze_market_history("XAUUSD", "M5", objects)

    assert result.signal == "BUY"
    assert result.symbol == "XAUUSD"
