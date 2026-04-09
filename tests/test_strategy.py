import pandas as pd

from personal_agent.strategy import compute_band_prices


def test_compute_band_prices_basic():
    candles = pd.DataFrame(
        [
            {"low": 90, "high": 110},
            {"low": 95, "high": 120},
            {"low": 100, "high": 130},
        ]
    )
    band = compute_band_prices(candles, lookback_days=3, buy_buffer_bps=0, sell_buffer_bps=0, tick_size=1.0)
    assert band.buy_price == 90.0
    assert band.sell_price == 130.0


def test_compute_band_prices_never_inverts():
    candles = pd.DataFrame([{"low": 100, "high": 100}])
    band = compute_band_prices(candles, lookback_days=1, buy_buffer_bps=0, sell_buffer_bps=0, tick_size=1.0)
    assert band.sell_price > band.buy_price

