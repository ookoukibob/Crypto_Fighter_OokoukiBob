# Crypto Fighter

**Cross-Exchange Paper Trading Terminal**

Crypto Fighter is a standalone research terminal for observing public spot order books across cryptocurrency exchanges and experimenting with cross-exchange execution in a local virtual account.

> Simulation only. The application does not connect to private exchange accounts, place live orders, deposit, or withdraw funds.

## Features

- Public Binance and OKX Spot order-book feeds
- BTC/USDT, ETH/USDT, and SOL/USDT market watch by default
- Two-way cross-exchange spread estimates using visible order-book depth
- Configurable per-leg taker-fee assumptions
- Persistent local SQLite paper account with virtual balances and inventory
- Paired paper execution, fill ledger, and mark-to-market portfolio view
- Local JSON API and a stable Python application facade for future CLI/MCP integrations

## Quick start

Requires Python 3.11+.

```bash
git clone https://github.com/ookoukibob/Crypto_Fighter_OokoukiBob.git
cd Crypto_Fighter_OokoukiBob
python -m venv .venv
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
python -m crypto_fighter --gui
```

macOS / Linux:

```bash
source .venv/bin/activate
pip install -e ".[dev]"
python -m crypto_fighter --gui
```

Open **http://127.0.0.1:8765** in your browser.

## Paper account

On first launch, the local account is seeded with 100 USDT cash and 10 USDT-equivalent of each configured base asset per venue. The SQLite database is stored at `data/paper_account.sqlite3` and ignored by Git.

A simulated trade buys the base asset by walking the buy venue's asks and sells the same quantity against pre-funded inventory on the other venue's bids. Both legs are checked against visible depth, virtual balances, market-data freshness, and quote fetch-time skew before the account is updated.

### PnL definitions

- **Realized edge PnL** is sell-leg proceeds minus buy-leg cost and modeled fees for each paired paper fill. It measures the simulated spread captured; it is not accounting PnL based on historical inventory cost basis.
- **Total PnL** is current portfolio equity marked at each venue's latest mid-price minus initial marked equity. It includes market movement and inventory redistribution.

The configured fee is an assumption, not a guaranteed exchange fee schedule.

## API and agent integration

The local server exposes:

- `GET /api/health`
- `GET /api/state`
- `POST /api/trade`
- `POST /api/reset`

The Python application facade is `crypto_fighter.server.TradingApplication`. See [docs/agent-interface.md](docs/agent-interface.md) for method contracts and the intended future MCP adapter boundary.

The server binds to `127.0.0.1` by default. Do not expose it to an untrusted network.

## Scope and limitations

Crypto Fighter owns market-data ingestion, order-book normalization, execution-cost estimation, virtual portfolio accounting, and paper execution. Strategy research, predictive models, signal generation, and machine-learning algorithms remain in the separate [FX-OokoukiBob](https://github.com/ookoukibob/FX-OokoukiBob) repository and may integrate through the documented application/API boundary later. The included spread evaluator is an execution-cost calculator, not a predictive strategy model.

The initial feed uses REST polling, not synchronized low-latency WebSocket streams. Exchange-specific fee tiers/assets, tick and lot rules, minimum notionals, inventory rebalancing costs, queue position, and real execution latency are not modeled. A displayed opportunity is not a guaranteed executable profit.

## License

No license has been selected. All rights reserved by default until a license is added.
