from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from .strategy import compute_band_prices


@dataclass(frozen=True)
class PaperResult:
    symbol: str
    daily: pd.DataFrame
    trades: pd.DataFrame


def simulate_band_strategy(
    *,
    symbol: str,
    candles: pd.DataFrame,
    lookback_days: int,
    buy_buffer_bps: int,
    sell_buffer_bps: int,
    qty: int,
    tick_size: float = 0.05,
) -> PaperResult:
    """
    Local paper simulation:
    - Uses previous `lookback_days` candles to compute band for "today".
    - If not holding: buy if today's low <= buy_price.
    - If holding: sell if today's high >= sell_price.
    - No same-day buy+sell flip (agent wouldn't place SELL until a later run).

    Returns:
      - daily equity curve (per day P/L) and a trade blotter.
    """
    if candles.empty:
        raise ValueError("No candles provided")
    if qty <= 0:
        raise ValueError("qty must be > 0")
    if "date" not in candles.columns:
        raise ValueError("candles must include 'date'")

    df = candles.copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").reset_index(drop=True)

    required = {"open", "high", "low", "close"}
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"candles missing columns: {missing}")

    cash = 0.0
    position_qty = 0
    entry_price: float | None = None
    prev_equity: float | None = None

    daily_rows: list[dict] = []
    trade_rows: list[dict] = []

    for i in range(lookback_days, len(df)):
        today = df.iloc[i]
        window = df.iloc[i - lookback_days : i]
        band = compute_band_prices(
            candles=window,
            lookback_days=lookback_days,
            buy_buffer_bps=buy_buffer_bps,
            sell_buffer_bps=sell_buffer_bps,
            tick_size=tick_size,
        )

        action = ""
        fill_price: float | None = None

        if position_qty <= 0:
            if float(today["low"]) <= band.buy_price:
                action = "BUY"
                fill_price = float(band.buy_price)
                cash -= qty * fill_price
                position_qty = qty
                entry_price = fill_price
                trade_rows.append(
                    {
                        "date": today["date"],
                        "symbol": symbol,
                        "side": "BUY",
                        "qty": qty,
                        "price": fill_price,
                    }
                )
        else:
            if float(today["high"]) >= band.sell_price:
                action = "SELL"
                fill_price = float(band.sell_price)
                cash += position_qty * fill_price
                trade_rows.append(
                    {
                        "date": today["date"],
                        "symbol": symbol,
                        "side": "SELL",
                        "qty": position_qty,
                        "price": fill_price,
                        "pnl": (fill_price - float(entry_price or fill_price)) * position_qty,
                    }
                )
                position_qty = 0
                entry_price = None

        close = float(today["close"])
        equity = cash + position_qty * close
        daily_pnl = 0.0 if prev_equity is None else (equity - prev_equity)
        prev_equity = equity

        daily_rows.append(
            {
                "date": today["date"],
                "symbol": symbol,
                "buy_price": band.buy_price,
                "sell_price": band.sell_price,
                "action": action,
                "fill_price": fill_price,
                "position_qty": position_qty,
                "close": close,
                "cash": cash,
                "equity": equity,
                "daily_pnl": daily_pnl,
                "cum_pnl": equity,  # since starting equity is 0
            }
        )

    daily = pd.DataFrame(daily_rows)
    trades = pd.DataFrame(trade_rows)
    return PaperResult(symbol=symbol, daily=daily, trades=trades)


def aggregate_daily(results: list[PaperResult]) -> pd.DataFrame:
    if not results:
        return pd.DataFrame(columns=["date", "equity", "daily_pnl", "cum_pnl"])
    daily_all = pd.concat([r.daily[["date", "equity"]] for r in results], ignore_index=True)
    grouped = daily_all.groupby("date", as_index=False).agg(equity=("equity", "sum"))
    grouped = grouped.sort_values("date").reset_index(drop=True)
    grouped["daily_pnl"] = grouped["equity"].diff().fillna(0.0)
    grouped["cum_pnl"] = grouped["equity"]
    return grouped

