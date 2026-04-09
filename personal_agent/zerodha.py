from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import pandas as pd
from kiteconnect import KiteConnect


class ZerodhaClient:
    def __init__(self, api_key: str, access_token: str) -> None:
        self.kite = KiteConnect(api_key=api_key)
        self.kite.set_access_token(access_token)

    def set_access_token(self, access_token: str) -> None:
        self.kite.set_access_token(access_token)

    def instruments_df(self, data_dir: str, exchange: str) -> pd.DataFrame:
        """
        Fetch and cache instruments list (can be large). Cached per-exchange per-day.
        """
        Path(data_dir).mkdir(parents=True, exist_ok=True)
        today = date.today().isoformat()
        cache_path = Path(data_dir) / f"instruments_{exchange}_{today}.csv"
        if cache_path.exists():
            return pd.read_csv(cache_path)
        instruments = self.kite.instruments(exchange)
        df = pd.DataFrame(instruments)
        df.to_csv(cache_path, index=False)
        return df

    def instrument_token(self, data_dir: str, symbol: str) -> int:
        """
        symbol must be like 'NSE:RELIANCE' or 'BSE:SBIN'.
        """
        if ":" not in symbol:
            raise ValueError("symbol must be in EXCHANGE:TRADINGSYMBOL format, e.g. NSE:RELIANCE")
        exchange, tradingsymbol = symbol.split(":", 1)
        df = self.instruments_df(data_dir=data_dir, exchange=exchange)
        match = df[df["tradingsymbol"] == tradingsymbol]
        if match.empty:
            raise ValueError(f"tradingsymbol not found in {exchange} instruments: {tradingsymbol}")
        # Prefer equity if duplicates exist
        if "instrument_type" in match.columns:
            eq = match[match["instrument_type"] == "EQ"]
            if not eq.empty:
                match = eq
        token = int(match.iloc[0]["instrument_token"])
        return token

    def historical(self, instrument_token: int, interval: str, days: int) -> pd.DataFrame:
        to_dt = datetime.now()
        from_dt = to_dt - timedelta(days=int(max(days, 7)) * 2)  # includes weekends/holidays
        candles = self.kite.historical_data(instrument_token, from_dt, to_dt, interval)
        df = pd.DataFrame(candles)
        if df.empty:
            return df
        # ensure expected columns exist
        for col in ["open", "high", "low", "close", "volume"]:
            if col not in df.columns:
                df[col] = pd.NA
        df["date"] = pd.to_datetime(df["date"])
        return df.sort_values("date").tail(days).reset_index(drop=True)

    def holdings_qty(self, symbol: str) -> int:
        if ":" not in symbol:
            raise ValueError("symbol must be in EXCHANGE:TRADINGSYMBOL format")
        _, tradingsymbol = symbol.split(":", 1)
        holdings = self.kite.holdings()
        for h in holdings:
            if h.get("tradingsymbol") == tradingsymbol:
                return int(h.get("quantity") or 0)
        return 0

    def list_gtts(self) -> list[dict[str, Any]]:
        return self.kite.get_gtts()

    def place_gtt_single(
        self,
        exchange: str,
        tradingsymbol: str,
        transaction_type: str,
        quantity: int,
        trigger_price: float,
        limit_price: float,
        product: str,
        order_type: str,
    ) -> int:
        resp = self.kite.place_gtt(
            trigger_type=self.kite.GTT_TYPE_SINGLE,
            tradingsymbol=tradingsymbol,
            exchange=exchange,
            trigger_values=[trigger_price],
            last_price=trigger_price,
            orders=[
                {
                    "transaction_type": transaction_type,
                    "quantity": quantity,
                    "order_type": order_type,
                    "product": product,
                    "price": limit_price,
                }
            ],
        )
        return int(resp["trigger_id"])

    def modify_gtt_single(
        self,
        trigger_id: int,
        exchange: str,
        tradingsymbol: str,
        transaction_type: str,
        quantity: int,
        trigger_price: float,
        limit_price: float,
        product: str,
        order_type: str,
    ) -> int:
        resp = self.kite.modify_gtt(
            trigger_id=trigger_id,
            trigger_type=self.kite.GTT_TYPE_SINGLE,
            tradingsymbol=tradingsymbol,
            exchange=exchange,
            trigger_values=[trigger_price],
            last_price=trigger_price,
            orders=[
                {
                    "transaction_type": transaction_type,
                    "quantity": quantity,
                    "order_type": order_type,
                    "product": product,
                    "price": limit_price,
                }
            ],
        )
        return int(resp["trigger_id"])
