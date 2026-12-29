

def test_exponential_moving_average():
    from decimal import Decimal

    from app.ai.indicators import exponential_moving_average

    prices = [
        Decimal("10"),
        Decimal("11"),
        Decimal("12"),
        Decimal("13"),
        Decimal("14"),
    ]

    result = exponential_moving_average(prices, 3)

    assert result == Decimal("13.00")


def test_exponential_moving_average_rejects_invalid_period():
    from decimal import Decimal

    import pytest

    from app.ai.indicators import exponential_moving_average

    prices = [Decimal("10"), Decimal("11"), Decimal("12")]

    with pytest.raises(ValueError, match="period"):
        exponential_moving_average(prices, 0)


def test_exponential_moving_average_requires_enough_prices():
    from decimal import Decimal

    import pytest

    from app.ai.indicators import exponential_moving_average

    prices = [Decimal("10"), Decimal("11")]

    with pytest.raises(ValueError, match="not enough prices"):
        exponential_moving_average(prices, 3)


def test_rsi_returns_100_for_continuously_rising_prices():
    from decimal import Decimal
    from app.ai.indicators import relative_strength_index

    prices = [Decimal(str(100 + i)) for i in range(15)]

    assert relative_strength_index(prices, 14) == Decimal("100")


def test_rsi_returns_zero_for_continuously_falling_prices():
    from decimal import Decimal
    from app.ai.indicators import relative_strength_index

    prices = [Decimal(str(200 - i)) for i in range(15)]

    assert relative_strength_index(prices, 14) == Decimal("0.00")


def test_rsi_returns_50_for_flat_prices():
    from decimal import Decimal
    from app.ai.indicators import relative_strength_index

    prices = [Decimal("100")] * 15

    assert relative_strength_index(prices, 14) == Decimal("50.00")


def test_rsi_rejects_insufficient_prices():
    from decimal import Decimal
    import pytest
    from app.ai.indicators import relative_strength_index

    prices = [Decimal("100")] * 14

    with pytest.raises(ValueError, match="not enough prices"):
        relative_strength_index(prices, 14)
