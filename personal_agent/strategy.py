from __future__ import annotations

import pandas as pd

from .util import BandPrices, bps_to_fraction, round_to_tick


def compute_band_prices(
    candles: pd.DataFrame,
    lookback_days: int,
    buy_buffer_bps: int,
    sell_buffer_bps: int,
    tick_size: float = 0.05,
) -> BandPrices:
    """
    Simple band:
      buy_price  ~ recent lookback low  + buffer
      sell_price ~ recent lookback high - buffer
    """
    if candles.empty:
        raise ValueError("No candles to compute band prices")

    window = candles.tail(lookback_days)
    low = float(window["low"].min())
    high = float(window["high"].max())

    buy_price = low * (1.0 + bps_to_fraction(buy_buffer_bps))
    sell_price = high * (1.0 - bps_to_fraction(sell_buffer_bps))

    buy_price = round_to_tick(buy_price, tick_size=tick_size)
    sell_price = round_to_tick(sell_price, tick_size=tick_size)

    # sanity: never invert
    if sell_price <= buy_price:
        mid = (low + high) / 2.0
        buy_price = round_to_tick(mid * 0.99, tick_size=tick_size)
        sell_price = round_to_tick(mid * 1.01, tick_size=tick_size)

    return BandPrices(buy_price=buy_price, sell_price=sell_price)

