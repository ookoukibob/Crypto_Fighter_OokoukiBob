from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class OrderBook:
    exchange: str
    symbol: str
    bids: tuple[tuple[float, float], ...]
    asks: tuple[tuple[float, float], ...]
    received_at: float
    exchange_timestamp_ms: int | None = None

    def validate(self) -> None:
        if not self.bids or not self.asks:
            raise ValueError(f"{self.exchange} {self.symbol}: empty bid or ask side")
        if any(price <= 0 or qty <= 0 for price, qty in self.bids + self.asks):
            raise ValueError(f"{self.exchange} {self.symbol}: prices and quantities must be positive")
        if any(self.bids[i][0] < self.bids[i + 1][0] for i in range(len(self.bids) - 1)):
            raise ValueError(f"{self.exchange} {self.symbol}: bids must be descending")
        if any(self.asks[i][0] > self.asks[i + 1][0] for i in range(len(self.asks) - 1)):
            raise ValueError(f"{self.exchange} {self.symbol}: asks must be ascending")
