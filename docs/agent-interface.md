# Application interface contract

The native desktop GUI is a client of the application layer, not the owner of trading logic. CLI automation and a future MCP adapter should call the same public methods on `crypto_fighter.application.TradingApplication` or the underlying domain services.

## Stable application methods

- `start() / stop()`: manage the background public-market-data poller.
- `get_state() -> dict`: current public order books, fee-adjusted spread estimates, paper account, balances, and recent fills.
- `execute_paper_trade(symbol, buy_exchange, sell_exchange, budget) -> dict`: validate freshness/depth/inventory, then atomically record a simulated two-leg spot fill.
- `reset_paper_account(seed_quote=None, seed_inventory_quote=None) -> dict`: reset local paper balances and trade ledger.

## Runtime boundary

The desktop application uses Tkinter and calls the application facade directly. There is no local HTTP server, browser dashboard, web asset bundle, or network-accessible control endpoint.

Market data is fetched from public exchange endpoints. The paper account is stored locally in SQLite. There is intentionally no live-order execution, account credentials, deposit, or withdrawal functionality.

## MCP design direction

A future MCP adapter should expose read-only tools first (`get_market_state`, `list_opportunities`, `get_paper_account`, `get_trade_history`) and a clearly named simulation tool (`execute_paper_trade`). Tool schemas should make the paper-only boundary explicit. The adapter must call the same application methods; it must not duplicate pricing or portfolio logic.

## Separation from strategy research

This repository owns market data, order-book normalization, execution-cost estimation, and paper execution. Predictive models and strategy/signal algorithms belong in the separate FX-OokoukiBob research repository.
