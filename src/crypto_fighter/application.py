"""Application facade shared by the desktop GUI and automation clients."""
from __future__ import annotations

import time

from .arbitrage import scan_pair
from .market import DEFAULT_SYMBOLS, MarketDataService
from .paper import PaperBroker


class TradingApplication:
    """Coordinates public market data and the persistent local paper account."""

    def __init__(self, symbols=DEFAULT_SYMBOLS, depth=20, interval=1.5,
                 fee_bps=10.0, quote_budget=10.0, database="data/paper_account.sqlite3"):
        self.symbols = tuple(symbols)
        self.depth = depth
        self.interval = interval
        self.fee_bps = fee_bps
        self.quote_budget = quote_budget
        self.market = MarketDataService(self.symbols, depth, interval)
        self.paper = PaperBroker(database)

    def start(self):
        self.market.start()

    def stop(self):
        self.market.stop()

    def get_state(self):
        all_books, errors, updated = self.market.snapshot()
        now = time.time()
        books = {key: book for key, book in all_books.items() if now - book.received_at <= 5.0}
        opportunities = []
        for symbol in self.symbols:
            first = books.get(("Binance", symbol))
            second = books.get(("OKX", symbol))
            if first and second:
                for item in scan_pair(first, second, self.quote_budget, self.fee_bps / 10000):
                    opportunities.append({
                        "symbol": item.symbol,
                        "buy_exchange": item.buy_exchange,
                        "sell_exchange": item.sell_exchange,
                        "base_quantity": item.base_quantity,
                        "buy_vwap": item.buy_vwap,
                        "sell_vwap": item.sell_vwap,
                        "buy_notional": item.buy_notional,
                        "sell_notional": item.sell_notional,
                        "fees": item.buy_fee + item.sell_fee,
                        "net_pnl": item.net_pnl,
                        "net_return_pct": item.net_return_pct,
                        "fetch_skew_ms": item.fetch_skew_ms,
                    })
        opportunities.sort(key=lambda item: item["net_pnl"], reverse=True)
        serialized = []
        for (exchange, symbol), book in sorted(all_books.items()):
            serialized.append({
                "exchange": exchange, "symbol": symbol,
                "bid": book.bids[0][0], "ask": book.asks[0][0],
                "bid_size": book.bids[0][1], "ask_size": book.asks[0][1],
                "mid": (book.bids[0][0] + book.asks[0][0]) / 2,
                "received_at": book.received_at,
                "age_ms": max(0, (now - book.received_at) * 1000),
            })
        complete = all((venue, symbol) in books for venue in ("Binance", "OKX") for symbol in self.symbols)
        account = self.paper.state(books) if complete else {
            "initialized": False, "initial_equity": 0, "equity": 0,
            "unrealized_and_mark_to_market_pnl": 0, "realized_edge_pnl": 0,
            "trade_count": 0, "balances": [], "trades": [],
        }
        return {
            "ok": True, "updated_at": updated, "symbols": list(self.symbols),
            "fee_bps_per_leg": self.fee_bps, "quote_budget": self.quote_budget,
            "books": serialized, "opportunities": opportunities,
            "account": account, "errors": errors,
        }

    def execute_paper_trade(self, symbol, buy_exchange, sell_exchange, budget):
        books, _, _ = self.market.snapshot()
        now = time.time()
        books = {key: book for key, book in books.items() if now - book.received_at <= 5.0}
        buy = books.get((buy_exchange, symbol))
        sell = books.get((sell_exchange, symbol))
        if not buy or not sell:
            raise ValueError("No complete fresh order book for this route")
        return self.paper.execute(buy, sell, float(budget), self.fee_bps / 10000)

    def reset_paper_account(self, seed_quote=None, seed_inventory_quote=None):
        books, _, _ = self.market.snapshot()
        now = time.time()
        books = {key: book for key, book in books.items() if now - book.received_at <= 5.0}
        if not all((venue, symbol) in books for venue in ("Binance", "OKX") for symbol in self.symbols):
            raise RuntimeError("Waiting for a complete fresh market-data snapshot")
        return self.paper.reset(books, seed_quote, seed_inventory_quote)
