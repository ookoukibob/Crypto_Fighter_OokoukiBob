from __future__ import annotations
import threading, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from .exchanges import fetch_binance, fetch_okx

DEFAULT_SYMBOLS = ("BTC/USDT", "ETH/USDT", "SOL/USDT")

class MarketDataService:
    """Background public-market-data poller."""
    def __init__(self, symbols=DEFAULT_SYMBOLS, depth=20, interval=1.5):
        self.symbols, self.depth, self.interval = tuple(symbols), depth, interval
        self._lock = threading.RLock()
        self._books, self._errors, self._updated_at = {}, {}, None
        self._stop, self._thread = threading.Event(), None

    def start(self):
        if self._thread and self._thread.is_alive(): return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="market-data-poller", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread: self._thread.join(timeout=3)

    def _run(self):
        while not self._stop.is_set():
            started = time.monotonic()
            self.refresh_once()
            self._stop.wait(max(0.1, self.interval - (time.monotonic() - started)))

    def refresh_once(self):
        jobs, errors = {}, {}
        with ThreadPoolExecutor(max_workers=max(2, len(self.symbols)*2)) as pool:
            for symbol in self.symbols:
                jobs[pool.submit(fetch_binance, symbol, self.depth)] = ("Binance", symbol)
                jobs[pool.submit(fetch_okx, symbol, self.depth)] = ("OKX", symbol)
            for future in as_completed(jobs):
                key = jobs[future]
                try:
                    book = future.result()
                    with self._lock: self._books[(book.exchange, book.symbol)] = book
                except Exception as exc:
                    errors[f"{key[0]}:{key[1]}"] = f"{type(exc).__name__}: {exc}"
        with self._lock:
            self._errors, self._updated_at = errors, time.time()

    def snapshot(self):
        with self._lock: return dict(self._books), dict(self._errors), self._updated_at
