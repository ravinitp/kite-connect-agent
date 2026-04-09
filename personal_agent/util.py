from __future__ import annotations

from dataclasses import dataclass


def bps_to_fraction(bps: int) -> float:
    return bps / 10_000.0


def round_to_tick(price: float, tick_size: float = 0.05) -> float:
    if tick_size <= 0:
        return float(price)
    return round(price / tick_size) * tick_size


def pct_diff(a: float, b: float) -> float:
    if a == 0:
        return 0.0
    return abs(a - b) / abs(a)


@dataclass(frozen=True)
class BandPrices:
    buy_price: float
    sell_price: float

