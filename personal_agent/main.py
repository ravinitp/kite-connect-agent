from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from kiteconnect.exceptions import TokenException

from .auth import ensure_access_token
from .config import AgentSettings
from .gtt_manager import DesiredGTT, find_existing_gtt, should_update
from .paper import aggregate_daily, simulate_band_strategy
from .state import AgentState
from .strategy import compute_band_prices
from .zerodha import ZerodhaClient


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Local agent to manage Zerodha GTT orders.")
    p.add_argument(
        "--symbols",
        required=True,
        help="Comma-separated symbols in EXCHANGE:TRADINGSYMBOL format (e.g. NSE:RELIANCE,NSE:TCS).",
    )
    p.add_argument("--qty", type=int, default=1, help="Default quantity for BUY when no holdings.")
    p.add_argument("--dry-run", action="store_true", help="Do not place/modify any GTTs.")
    p.add_argument(
        "--paper",
        action="store_true",
        help="Paper-simulate strategy and print daily P/L (no GTT create/modify).",
    )
    p.add_argument(
        "--paper-days",
        type=int,
        default=120,
        help="How many recent trading days to include in paper simulation (plus lookback).",
    )
    p.add_argument(
        "--paper-out",
        default="",
        help="Optional CSV output path for paper report (portfolio daily P/L).",
    )
    return p.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    settings = AgentSettings()
    dry_run = bool(args.dry_run or settings.agent_dry_run)

    symbols = [s.strip() for s in args.symbols.split(",") if s.strip()]
    if not symbols:
        raise ValueError("No symbols provided")

    def run_once(access_token: str) -> int:
        z = ZerodhaClient(api_key=settings.kite_api_key, access_token=access_token)
        state = AgentState.load(settings.agent_state_dir)

        def run_paper() -> int:
            results = []
            for symbol in symbols:
                token = z.instrument_token(data_dir=settings.agent_data_dir, symbol=symbol)
                days = int(args.paper_days) + int(settings.agent_lookback_days) + 5
                candles = z.historical(token, interval=settings.agent_interval, days=days)
                r = simulate_band_strategy(
                    symbol=symbol,
                    candles=candles,
                    lookback_days=settings.agent_lookback_days,
                    buy_buffer_bps=settings.agent_buy_buffer_bps,
                    sell_buffer_bps=settings.agent_sell_buffer_bps,
                    qty=int(args.qty),
                )
                results.append(r)

            portfolio = aggregate_daily(results)
            if args.paper_out:
                out_path = Path(args.paper_out)
                out_path.parent.mkdir(parents=True, exist_ok=True)
                portfolio.to_csv(out_path, index=False)
                print(f"[OK] wrote paper report: {out_path}")
            else:
                tail = portfolio.tail(15).copy()
                tail["date"] = tail["date"].dt.strftime("%Y-%m-%d")
                print(tail.to_string(index=False))
                if not portfolio.empty:
                    print(f"[OK] cumulative P/L: {float(portfolio.iloc[-1]['cum_pnl']):.2f}")
            return 0

        if args.paper:
            return run_paper()

        gtts = z.list_gtts()
        for symbol in symbols:
            entry = state.ensure_symbol(symbol)
            exchange, tradingsymbol = symbol.split(":", 1)

            qty_holdings = z.holdings_qty(symbol)
            token = z.instrument_token(data_dir=settings.agent_data_dir, symbol=symbol)
            candles = z.historical(token, interval=settings.agent_interval, days=settings.agent_lookback_days)
            band = compute_band_prices(
                candles=candles,
                lookback_days=settings.agent_lookback_days,
                buy_buffer_bps=settings.agent_buy_buffer_bps,
                sell_buffer_bps=settings.agent_sell_buffer_bps,
            )

            # Maintain BUY if not holding; SELL if holding.
            if qty_holdings <= 0:
                desired = DesiredGTT(
                    symbol=symbol,
                    side="BUY",
                    quantity=int(args.qty),
                    trigger_price=band.buy_price,
                    limit_price=band.buy_price,
                )
                existing = find_existing_gtt(gtts, symbol, "BUY", entry.get("buy_gtt_id"))
                if existing is None:
                    order_value = desired.quantity * desired.limit_price
                    if order_value > settings.agent_max_order_value_inr:
                        print(f"[SKIP] {symbol} BUY value {order_value:.2f} > max cap", file=sys.stderr)
                        continue
                    if dry_run:
                        print(
                            f"[DRY] place BUY GTT {symbol} qty={desired.quantity} price={desired.limit_price}"
                        )
                        continue
                    trigger_id = z.place_gtt_single(
                        exchange=exchange,
                        tradingsymbol=tradingsymbol,
                        transaction_type="BUY",
                        quantity=desired.quantity,
                        trigger_price=desired.trigger_price,
                        limit_price=desired.limit_price,
                        product=desired.product,
                        order_type=desired.order_type,
                    )
                    entry["buy_gtt_id"] = trigger_id
                    state.mark_updated(symbol)
                    print(f"[OK] placed BUY GTT {symbol} id={trigger_id} price={desired.limit_price}")
                else:
                    if not should_update(existing, desired, settings.agent_min_update_bps):
                        print(f"[KEEP] {symbol} BUY GTT id={existing.get('id')}")
                        continue
                    trigger_id = int(existing.get("id"))
                    if dry_run:
                        print(f"[DRY] modify BUY GTT {symbol} id={trigger_id} price={desired.limit_price}")
                        continue
                    new_id = z.modify_gtt_single(
                        trigger_id=trigger_id,
                        exchange=exchange,
                        tradingsymbol=tradingsymbol,
                        transaction_type="BUY",
                        quantity=desired.quantity,
                        trigger_price=desired.trigger_price,
                        limit_price=desired.limit_price,
                        product=desired.product,
                        order_type=desired.order_type,
                    )
                    entry["buy_gtt_id"] = new_id
                    state.mark_updated(symbol)
                    print(f"[OK] modified BUY GTT {symbol} id={new_id} price={desired.limit_price}")
            else:
                desired = DesiredGTT(
                    symbol=symbol,
                    side="SELL",
                    quantity=int(qty_holdings),
                    trigger_price=band.sell_price,
                    limit_price=band.sell_price,
                )
                existing = find_existing_gtt(gtts, symbol, "SELL", entry.get("sell_gtt_id"))
                if existing is None:
                    if dry_run:
                        print(
                            f"[DRY] place SELL GTT {symbol} qty={desired.quantity} price={desired.limit_price}"
                        )
                        continue
                    trigger_id = z.place_gtt_single(
                        exchange=exchange,
                        tradingsymbol=tradingsymbol,
                        transaction_type="SELL",
                        quantity=desired.quantity,
                        trigger_price=desired.trigger_price,
                        limit_price=desired.limit_price,
                        product=desired.product,
                        order_type=desired.order_type,
                    )
                    entry["sell_gtt_id"] = trigger_id
                    state.mark_updated(symbol)
                    print(f"[OK] placed SELL GTT {symbol} id={trigger_id} price={desired.limit_price}")
                else:
                    if not should_update(existing, desired, settings.agent_min_update_bps):
                        print(f"[KEEP] {symbol} SELL GTT id={existing.get('id')}")
                        continue
                    trigger_id = int(existing.get("id"))
                    if dry_run:
                        print(f"[DRY] modify SELL GTT {symbol} id={trigger_id} price={desired.limit_price}")
                        continue
                    new_id = z.modify_gtt_single(
                        trigger_id=trigger_id,
                        exchange=exchange,
                        tradingsymbol=tradingsymbol,
                        transaction_type="SELL",
                        quantity=desired.quantity,
                        trigger_price=desired.trigger_price,
                        limit_price=desired.limit_price,
                        product=desired.product,
                        order_type=desired.order_type,
                    )
                    entry["sell_gtt_id"] = new_id
                    state.mark_updated(symbol)
                    print(f"[OK] modified SELL GTT {symbol} id={new_id} price={desired.limit_price}")

        state.save(settings.agent_state_dir)
        return 0

    auth = ensure_access_token(settings)
    try:
        return run_once(auth.access_token)
    except TokenException:
        # Access token likely expired; re-auth once (interactive) and retry.
        auth2 = ensure_access_token(settings, force=True)
        return run_once(auth2.access_token)


if __name__ == "__main__":
    raise SystemExit(main(os.sys.argv[1:]))
