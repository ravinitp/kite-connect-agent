# Kite Personal Agent (Local)

This is a **local-only** personal agent that:

- Pulls **historical OHLC** data from Zerodha Kite Connect.
- Computes a simple “buy-near-recent-low / sell-near-recent-high” band.
- **Creates or modifies** Zerodha **GTT** orders so your triggers stay updated.

## Important

- This is **not financial advice**. Use at your own risk.
- Start with `--dry-run`. Then validate in a small quantity / paper process.
- Kite access tokens expire; you must refresh them per Zerodha’s flow.

## Setup

1) Create a virtualenv and install:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -e ".[dev]"
```

2) Copy env file:

```bash
cp .env.example .env
```

3) Fill in:

- `KITE_API_KEY`
- `KITE_ACCESS_TOKEN` (optional if you provide `KITE_API_SECRET` and generate token at runtime)
- `KITE_API_SECRET` (optional; enables runtime generation of `access_token`)

## Run

Dry run:

```bash
python -m personal_agent.main --symbols NSE:RELIANCE,NSE:TCS --dry-run
```

If `KITE_ACCESS_TOKEN` is missing/expired and `KITE_API_SECRET` is set, the app will print a login URL and ask you to paste the `request_token` (interactive) to generate a fresh `access_token` for that run.

Paper simulation (no GTT writes; prints daily P/L and total):

```bash
python -m personal_agent.main --symbols NSE:RELIANCE,NSE:TCS --paper --paper-days 180
```

Paper simulation with CSV output:

```bash
python -m personal_agent.main --symbols NSE:RELIANCE,NSE:TCS --paper --paper-out state/paper_portfolio.csv
```

Real run (creates/modifies GTT):

```bash
python -m personal_agent.main --symbols NSE:RELIANCE,NSE:TCS
```

## What it does (high level)

- If you **don’t hold** the stock, it maintains a **BUY** GTT near the computed lower band.
- If you **do hold** the stock, it maintains a **SELL** GTT near the computed upper band.

State is stored locally in `state/state.json` (GTT ids, last update timestamps).
