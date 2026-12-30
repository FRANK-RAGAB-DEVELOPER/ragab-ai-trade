from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.services.market_candle import MarketCandle
from app.services.timeframes import normalize_timeframe


def test_market_candle_stores_ohlc_data():
    timestamp = datetime(2026, 9, 20, tzinfo=timezone.utc)

    candle = MarketCandle(
        symbol="XAU/USD",
        timeframe="M5",
        timestamp=timestamp,
        open=Decimal("3400"),
        high=Decimal("3410"),
        low=Decimal("3395"),
        close=Decimal("3405"),
        volume=Decimal("123.45"),
    )

    assert candle.symbol == "XAU/USD"
    assert candle.timeframe == "M5"
    assert candle.timestamp == timestamp
    assert candle.open == Decimal("3400")
    assert candle.high == Decimal("3410")
    assert candle.low == Decimal("3395")
    assert candle.close == Decimal("3405")
    assert candle.volume == Decimal("123.45")


@pytest.mark.parametrize(
    ("internal", "external"),
    [
        ("M1", "1min"),
        ("M5", "5min"),
        ("M15", "15min"),
        ("M30", "30min"),
        ("H1", "1h"),
        ("H4", "4h"),
        ("D1", "1day"),
    ],
)
def test_normalize_timeframe(internal, external):
    assert normalize_timeframe(internal) == external


def test_normalize_timeframe_accepts_lowercase_and_whitespace():
    assert normalize_timeframe(" m5 ") == "5min"


def test_normalize_timeframe_rejects_unknown_value():
    with pytest.raises(ValueError, match="Unsupported timeframe"):
        normalize_timeframe("M2")


@pytest.mark.parametrize(
    ("application_format", "external_format"),
    [
        ("1m", "1min"),
        ("5m", "5min"),
        ("15m", "15min"),
        ("30m", "30min"),
        ("1h", "1h"),
        ("4h", "4h"),
        ("1d", "1day"),
    ],
)
def test_normalize_timeframe_accepts_application_aliases(
    application_format, external_format
):
    assert normalize_timeframe(application_format) == external_format


@pytest.mark.parametrize("timeframe", [None, 15, 1.5])
def test_normalize_timeframe_rejects_non_string_values(timeframe):
    with pytest.raises(ValueError, match="Unsupported timeframe"):
        normalize_timeframe(timeframe)


@pytest.mark.parametrize("price", ["NaN", "Infinity", "-Infinity"])
def test_market_candle_rejects_non_finite_prices(price):
    with pytest.raises(ValueError):
        MarketCandle(
            symbol="XAU/USD",
            timeframe="M5",
            timestamp=datetime(2026, 9, 20, tzinfo=timezone.utc),
            open=Decimal(price),
            high=Decimal("3410"),
            low=Decimal("3395"),
            close=Decimal("3405"),
        )


def test_market_candle_rejects_naive_timestamp():
    with pytest.raises(ValueError, match="timezone-aware"):
        MarketCandle(
            symbol="XAU/USD",
            timeframe="M5",
            timestamp=datetime(2026, 9, 20),
            open=Decimal("3400"),
            high=Decimal("3410"),
            low=Decimal("3395"),
            close=Decimal("3405"),
        )


def make_valid_candle(**overrides):
    data = {
        "symbol": "XAU/USD",
        "timeframe": "M5",
        "timestamp": datetime(2026, 9, 20, tzinfo=timezone.utc),
        "open": Decimal("3400"),
        "high": Decimal("3410"),
        "low": Decimal("3395"),
        "close": Decimal("3405"),
        "volume": Decimal("100"),
    }
    data.update(overrides)
    return MarketCandle(**data)


@pytest.mark.parametrize("field", ["symbol", "timeframe"])
def test_market_candle_rejects_empty_text_fields(field):
    with pytest.raises(ValueError):
        make_valid_candle(**{field: "   "})


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("open", Decimal("0")),
        ("high", Decimal("-1")),
        ("low", Decimal("0")),
        ("close", Decimal("-1")),
    ],
)
def test_market_candle_rejects_non_positive_prices(field, value):
    with pytest.raises(ValueError):
        make_valid_candle(**{field: value})


def test_market_candle_rejects_high_below_low():
    with pytest.raises(ValueError, match="high cannot be below low"):
        make_valid_candle(high=Decimal("3390"))


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("open", Decimal("3420")),
        ("open", Decimal("3390")),
        ("close", Decimal("3420")),
        ("close", Decimal("3390")),
    ],
)
def test_market_candle_rejects_prices_outside_range(field, value):
    with pytest.raises(ValueError):
        make_valid_candle(**{field: value})


@pytest.mark.parametrize(
    "volume",
    [Decimal("-1"), Decimal("NaN"), Decimal("Infinity")],
)
def test_market_candle_rejects_invalid_volume(volume):
    with pytest.raises(ValueError):
        make_valid_candle(volume=volume)


def test_market_candle_is_immutable():
    from dataclasses import FrozenInstanceError

    candle = make_valid_candle()

    with pytest.raises(FrozenInstanceError):
        candle.close = Decimal("3420")
