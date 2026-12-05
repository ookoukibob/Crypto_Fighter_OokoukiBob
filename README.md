# Crypto Fighter

**From FX to crypto. The battlefield changes; volatility doesn't.**

Crypto Fighter is a cross-exchange cryptocurrency paper-trading terminal. It watches public spot order books, estimates whether a spread survives execution costs, and lets you test paired trades against a local virtual portfolio.

## Why “Crypto Fighter”?

A playful tribute to **《FX戦士くるみちゃん》 (FX Fighter Kurumi)** — and to the legendary market participant Kurumi herself.

The original battlefield is FX; ours is crypto. The name keeps the “Fighter” and swaps the market. Chinese readers may also hear the familiar **“韭留美”** wordplay in 久留美: a small reminder that markets have a long memory, while traders sometimes don't.

This is an independent software project inspired by the work's trading-world humor. It is not affiliated with, endorsed by, or an official product of the manga, its author, publisher, or any adaptation.

> **Paper trading only.** Crypto Fighter uses public market data and a local virtual account. It does not connect to private exchange accounts, submit live orders, or support deposits and withdrawals. The point is to test ideas before risking capital — preferably without becoming anyone's liquidity.

## What it does

- **Cross-exchange market watch** — public Binance and OKX Spot order books
- **Spread analysis** — both trade directions, visible depth, VWAP, and estimated fees
- **Virtual execution** — paired buy/sell simulation against pre-funded venue balances and inventory
- **Paper portfolio** — persistent SQLite account, balances, inventory, fills, and PnL
- **Local interface** — browser GUI, command-line scanner, and JSON API
- **Agent-ready boundary** — a Python application facade designed for future CLI and MCP integrations

Default markets: BTC/USDT, ETH/USDT, and SOL/USDT.

## Quick start

Requires Python 3.11+.

```bash
git clone https://github.com/ookoukibob/Crypto_Fighter_OokoukiBob.git
cd Crypto_Fighter_OokoukiBob
python -m venv .venv
```

**Windows PowerShell**

```powershell
.venv\\Scripts\\Activate.ps1
pip install -e ".[dev]"
python -m crypto_fighter --gui
```

**macOS / Linux**

```bash
source .venv/bin/activate
pip install -e ".[dev]"
python -m crypto_fighter --gui
```

Then open **http://127.0.0.1:8765**.

To run a one-shot command-line scan instead:

```bash
python -m crypto_fighter --once
```

## How the paper account works

On first launch, the local account is seeded with **100 USDT cash** and **10 USDT-equivalent of each configured base asset per exchange**. The database is stored at `data/paper_account.sqlite3` and is excluded from Git.

A simulated cross-exchange trade:

1. Buys the base asset by walking the buy venue's ask book.
2. Sells the same quantity against pre-funded inventory on the other venue's bid book.
3. Checks visible depth, virtual balances, market-data freshness, and quote timestamp skew before recording the paired fill.

The fee assumption is configurable and is applied per leg. It is a simulation parameter, not a statement of your actual exchange fee tier.

### Understanding PnL

- **Realized Edge PnL** = sell-leg proceeds − buy-leg cost − modeled fees. This measures the spread captured by paired simulated fills; it is not accounting profit based on historical inventory cost basis.
- **Total PnL** = current portfolio equity, marked using each venue's latest mid-price, minus initial marked equity. It includes market movement and inventory redistribution.

## Interfaces

### Browser GUI

Launch with `python -m crypto_fighter --gui`. The server binds to `127.0.0.1:8765` by default. Keep it on localhost unless you understand the security implications of exposing it to a network.

### Command line

The original scanner remains available. Useful options include:

- `--once` — scan once and exit
- `--symbols BTC/USDT ETH/USDT` — choose markets
- `--depth 20` — order-book depth
- `--fee-bps 10` — assumed taker fee per leg, in basis points

Run `python -m crypto_fighter --help` for the full list.

### Local JSON API

- `GET /api/health`
- `GET /api/state`
- `POST /api/trade`
- `POST /api/reset`

The Python application facade is `crypto_fighter.server.TradingApplication`. Its methods and the intended future MCP adapter boundary are documented in [docs/agent-interface.md](docs/agent-interface.md).

## Project boundary

Crypto Fighter is the **execution and simulation layer**:

- public market-data ingestion
- order-book normalization
- spread and execution-cost estimation
- virtual balances, inventory, and portfolio accounting
- paper execution and interfaces

Strategy research belongs in the separate [FX-OokoukiBob](https://github.com/ookoukibob/FX-OokoukiBob) repository:

- predictive and machine-learning models
- strategy and signal algorithms
- model evaluation and quantitative backtesting

The two projects are intended to connect through Crypto Fighter's application facade or local API. The spread evaluator included here is an execution-cost calculator, not a predictive trading strategy.

## Known limitations

This is a research prototype, not an exchange-grade execution system.

- Market data currently uses REST polling (about 1.5 seconds by default), not synchronized low-latency WebSocket feeds.
- Exchange-specific fee tiers, all venue-specific asset mappings, tick/lot rules, and minimum notionals are not fully modeled.
- Inventory rebalancing, transfer costs, queue position, and real execution latency are outside the current simulation.
- A displayed positive spread is not a guaranteed executable profit.

**No leverage. No live orders. No magic alpha. Just a place to test the idea before the market tests you.**

## License

No license has been selected. All rights reserved by default until a license is added.
