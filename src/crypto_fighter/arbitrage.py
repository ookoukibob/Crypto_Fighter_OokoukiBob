from __future__ import annotations

from dataclasses import dataclass

from .models import OrderBook


@dataclass(frozen=True, slots=True)
class Opportunity:
    symbol: str
    buy_exchange: str
    sell_exchange: str
    base_quantity: float
    buy_vwap: float
    sell_vwap: float
    buy_notional: float
    sell_notional: float
    buy_fee: float
    sell_fee: float
    net_pnl: float
    net_return_pct: float
    fetch_skew_ms: float


def _buy_with_quote_budget(
    asks: tuple[tuple[float, float], ...],
    quote_budget: float,
) -> tuple[float, float] | None:
    """Return (base acquired, quote spent), walking asks from best to worst."""
    remaining_quote = quote_budget
    base_bought = 0.0
    quote_spent = 0.0

    for price, available_base in asks:
        spend = min(remaining_quote, price * available_base)
        if spend <= 0:
            break
        base_bought += spend / price
        quote_spent += spend
        remaining_quote -= spend
        if remaining_quote <= max(1e-10, quote_budget * 1e-10):
            break

    if remaining_quote > max(1e-8, quote_budget * 1e-8):
        return None
    return base_bought, quote_spent


def _sell_base_into_bids(
    bids: tuple[tuple[float, float], ...],
    base_quantity: float,
) -> float | None:
    """Return quote proceeds, walking bids from best to worst."""
    remaining_base = base_quantity
    quote_received = 0.0

    for price, available_base in bids:
        sold = min(remaining_base, available_base)
        if sold > 0:
            quote_received += sold * price
            remaining_base -= sold
        if remaining_base <= max(1e-12, base_quantity * 1e-10):
            break

    if remaining_base > max(1e-10, base_quantity * 1e-8):
        return None
    return quote_received


def evaluate_direction(
    buy_book: OrderBook,
    sell_book: OrderBook,
    quote_budget: float,
    fee_rate: float,
) -> Opportunity | None:
    """Simulate buying on one venue and selling the acquired base on another.

    Fees are simplified as a percentage of quote notional on each leg.
    Exchange-specific fee currency and market rules are not modeled yet.
    """
    if buy_book.symbol != sell_book.symbol:
        raise ValueError("Cannot compare different symbols")
    if quote_budget <= 0:
        raise ValueError("quote_budget must be positive")
    if fee_rate < 0:
        raise ValueError("fee_rate cannot be negative")

    buy_result = _buy_with_quote_budget(buy_book.asks, quote_budget)
    if buy_result is None:
        return None

    base_quantity, buy_notional = buy_result
    sell_notional = _sell_base_into_bids(sell_book.bids, base_quantity)
    if sell_notional is None:
        return None

    buy_fee = buy_notional * fee_rate
    sell_fee = sell_notional * fee_rate
    total_cost = buy_notional + buy_fee
    net_proceeds = sell_notional - sell_fee
    net_pnl = net_proceeds - total_cost

    return Opportunity(
        symbol=buy_book.symbol,
        buy_exchange=buy_book.exchange,
        sell_exchange=sell_book.exchange,
        base_quantity=base_quantity,
        buy_vwap=buy_notional / base_quantity,
        sell_vwap=sell_notional / base_quantity,
        buy_notional=buy_notional,
        sell_notional=sell_notional,
        buy_fee=buy_fee,
        sell_fee=sell_fee,
        net_pnl=net_pnl,
        net_return_pct=(net_pnl / total_cost) * 100,
        fetch_skew_ms=abs(buy_book.received_at - sell_book.received_at) * 1000,
    )


def scan_pair(
    first: OrderBook,
    second: OrderBook,
    quote_budget: float,
    fee_rate: float,
) -> list[Opportunity]:
    """Evaluate both buy/sell directions for a pair of exchange books."""
    opportunities = []
    for buy_book, sell_book in ((first, second), (second, first)):
        result = evaluate_direction(buy_book, sell_book, quote_budget, fee_rate)
        if result is not None:
            opportunities.append(result)
    return sorted(opportunities, key=lambda item: item.net_pnl, reverse=True)
