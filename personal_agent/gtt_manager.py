from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from .util import pct_diff

Side = Literal["BUY", "SELL"]


@dataclass(frozen=True)
class DesiredGTT:
    symbol: str  # EXCHANGE:TRADINGSYMBOL
    side: Side
    quantity: int
    trigger_price: float
    limit_price: float
    product: str = "CNC"
    order_type: str = "LIMIT"


def _split_symbol(symbol: str) -> tuple[str, str]:
    if ":" not in symbol:
        raise ValueError("symbol must be EXCHANGE:TRADINGSYMBOL")
    exchange, tradingsymbol = symbol.split(":", 1)
    return exchange, tradingsymbol


def _gtt_orders(gtt: dict[str, Any]) -> list[dict[str, Any]]:
    condition = gtt.get("condition") or {}
    return condition.get("orders") or []


def _gtt_matches_symbol_side(gtt: dict[str, Any], tradingsymbol: str, side: Side) -> bool:
    if (gtt.get("tradingsymbol") or "").upper() != tradingsymbol.upper():
        return False
    orders = _gtt_orders(gtt)
    if not orders:
        return False
    tx = (orders[0].get("transaction_type") or "").upper()
    return tx == side


def _extract_gtt_prices(gtt: dict[str, Any]) -> tuple[float | None, float | None]:
    condition = gtt.get("condition") or {}
    trigger_values = condition.get("trigger_values") or []
    trigger_price = float(trigger_values[0]) if trigger_values else None
    orders = _gtt_orders(gtt)
    limit_price = float(orders[0].get("price")) if orders else None
    return trigger_price, limit_price


def should_update(existing_gtt: dict[str, Any], desired: DesiredGTT, min_update_bps: int) -> bool:
    trigger_price, limit_price = _extract_gtt_prices(existing_gtt)
    if trigger_price is None or limit_price is None:
        return True
    threshold = min_update_bps / 10_000.0
    return (pct_diff(trigger_price, desired.trigger_price) >= threshold) or (
        pct_diff(limit_price, desired.limit_price) >= threshold
    )


def find_existing_gtt(
    gtts: list[dict[str, Any]], symbol: str, side: Side, state_gtt_id: int | None
) -> dict[str, Any] | None:
    exchange, tradingsymbol = _split_symbol(symbol)
    _ = exchange

    if state_gtt_id is not None:
        for gtt in gtts:
            if int(gtt.get("id") or -1) == int(state_gtt_id):
                if _gtt_matches_symbol_side(gtt, tradingsymbol, side):
                    return gtt

    for gtt in gtts:
        if _gtt_matches_symbol_side(gtt, tradingsymbol, side):
            return gtt
    return None

