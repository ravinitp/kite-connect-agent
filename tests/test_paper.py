import pandas as pd

from personal_agent.paper import simulate_band_strategy


def test_paper_simulation_buy_then_sell():
    # Build a tiny dataset where:
    # - lookback=2
    # - day2 triggers BUY (low below lookback low)
    # - day3 triggers SELL (high above lookback high)
    candles = pd.DataFrame(
        [
            {"date": "2024-01-01", "open": 100, "high": 105, "low": 95, "close": 100},
            {"date": "2024-01-02", "open": 100, "high": 104, "low": 96, "close": 100},
            # today (i=2): lookback low=95 so buy_price=95; low=90 => buy
            {"date": "2024-01-03", "open": 99, "high": 101, "low": 90, "close": 95},
            # today (i=3): lookback high from days 1-2 = 105; sell_price=105; high=120 => sell
            {"date": "2024-01-04", "open": 110, "high": 120, "low": 109, "close": 110},
        ]
    )
    r = simulate_band_strategy(
        symbol="NSE:TEST",
        candles=candles,
        lookback_days=2,
        buy_buffer_bps=0,
        sell_buffer_bps=0,
        qty=1,
        tick_size=1.0,
    )
    assert len(r.trades) == 2
    assert list(r.trades["side"]) == ["BUY", "SELL"]
    assert float(r.trades.iloc[0]["price"]) == 95.0
    assert float(r.trades.iloc[1]["price"]) == 104.0
    # Net P/L should be +9
    assert abs(float(r.daily.iloc[-1]["cum_pnl"]) - 9.0) < 1e-9
