TIMEFRAME_MAP = {
    "M1": "1min",
    "M5": "5min",
    "M15": "15min",
    "M30": "30min",
    "H1": "1h",
    "H4": "4h",
    "D1": "1day",
    "1M": "1min",
    "5M": "5min",
    "15M": "15min",
    "30M": "30min",
    "1H": "1h",
    "4H": "4h",
    "1D": "1day",
}


def normalize_timeframe(timeframe: str) -> str:
    if not isinstance(timeframe, str):
        raise ValueError(f"Unsupported timeframe {timeframe!r}")

    normalized = timeframe.strip().upper()

    try:
        return TIMEFRAME_MAP[normalized]
    except KeyError as exc:
        supported = ", ".join(TIMEFRAME_MAP)
        raise ValueError(
            f"Unsupported timeframe {timeframe!r}. "
            f"Supported timeframes: {supported}"
        ) from exc
