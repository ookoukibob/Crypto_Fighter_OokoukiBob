from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request

from .models import OrderBook


BINANCE_BASE = "https://data-api.binance.vision"
OKX_BASE = "https://www.okx.com"


def _get_json(url: str, timeout: float = 8.0) -> dict:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "Crypto Fighter/0.1"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _levels(raw: list[list[str]]) -> tuple[tuple[float, float], ...]:
    return tuple((float(price), float(quantity)) for price, quantity, *_ in raw)


def fetch_binance(symbol: str, depth: int = 20) -> OrderBook:
    """Fetch a Binance Spot order book. symbol format: BTC/USDT."""
    market = symbol.replace("/", "").upper()
    query = urllib.parse.urlencode({"symbol": market, "limit": depth})
    payload = _get_json(f"{BINANCE_BASE}/api/v3/depth?{query}")
    book = OrderBook(
        exchange="Binance",
        symbol=symbol.upper(),
        bids=_levels(payload["bids"]),
        asks=_levels(payload["asks"]),
        received_at=time.time(),
        exchange_timestamp_ms=None,
    )
    book.validate()
    return book


def fetch_okx(symbol: str, depth: int = 20) -> OrderBook:
    """Fetch an OKX Spot order book. symbol format: BTC/USDT."""
    inst_id = symbol.replace("/", "-").upper()
    query = urllib.parse.urlencode({"instId": inst_id, "sz": depth})
    payload = _get_json(f"{OKX_BASE}/api/v5/market/books?{query}")

    if payload.get("code") != "0" or not payload.get("data"):
        raise RuntimeError(f"OKX API error for {inst_id}: {payload}")

    raw_book = payload["data"][0]
    book = OrderBook(
        exchange="OKX",
        symbol=symbol.upper(),
        bids=_levels(raw_book["bids"]),
        asks=_levels(raw_book["asks"]),
        received_at=time.time(),
        exchange_timestamp_ms=int(raw_book["ts"]),
    )
    book.validate()
    return book
