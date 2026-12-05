# Agent interface contract

The GUI is a client of the application layer, not the owner of trading logic. Future CLI automation and an MCP server should call the same public methods on `crypto_fighter.server.TradingApplication` or the underlying domain services.

## Stable application methods

- `get_state() -> dict`: current public order books, fee-adjusted spread estimates, paper account, balances, and recent fills.
- `execute_paper_trade(symbol, buy_exchange, sell_exchange, budget) -> dict`: validate freshness/depth/inventory, then atomically record a simulated two-leg spot fill.
- `reset_paper_account(seed_quote=None, seed_inventory_quote=None) -> dict`: reset local paper balances and trade ledger.

## Local HTTP API

The local GUI server exposes JSON endpoints:

- `GET /api/health`
- `GET /api/state`
- `POST /api/trade` with `symbol`, `buy_exchange`, `sell_exchange`, `budget`
- `POST /api/reset` with optional `seed_quote`, `seed_inventory_quote`

The server binds to `127.0.0.1` by default. Do not expose it to an untrusted network. There is intentionally no endpoint for live orders, account credentials, deposits, or withdrawals.

## MCP design direction

A future MCP adapter should expose read-only tools first (`get_market_state`, `list_opportunities`, `get_paper_account`, `get_trade_history`) and a clearly named simulation tool (`execute_paper_trade`). Tool schemas should make the paper-only boundary explicit. The MCP adapter should call the same application methods; it must not duplicate pricing or portfolio logic.

## Separation from strategy research

This repository owns market data, order-book normalization, execution-cost estimation, and paper execution. Predictive models and strategy/signal algorithms belong in the separate FX-OokoukiBob research repository. Integrations should call this repository's documented application facade or local API rather than copy trading-account logic into model code.
