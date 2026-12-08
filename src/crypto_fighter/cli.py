from __future__ import annotations

import argparse
import time
from concurrent.futures import ThreadPoolExecutor

from .arbitrage import scan_pair
from .exchanges import fetch_binance, fetch_okx
from .market import DEFAULT_SYMBOLS


def scan_once(symbols, depth, budget, fee_bps):
    fee_rate = fee_bps / 10000
    print(f"\n{'PAIR':<12} {'BUY':<10} {'SELL':<10} {'BUY VWAP':>14} {'SELL VWAP':>14} {'NET PNL':>12} {'NET %':>9} {'SKEW':>9}")
    print("-" * 105)
    for symbol in symbols:
        try:
            with ThreadPoolExecutor(max_workers=2) as pool:
                first = pool.submit(fetch_binance, symbol, depth)
                second = pool.submit(fetch_okx, symbol, depth)
                a, b = first.result(), second.result()
            for item in scan_pair(a, b, budget, fee_rate):
                print(f"{item.symbol:<12} {item.buy_exchange:<10} {item.sell_exchange:<10} {item.buy_vwap:>14,.4f} {item.sell_vwap:>14,.4f} {item.net_pnl:>12,.6f} {item.net_return_pct:>8.4f}% {item.fetch_skew_ms:>7.0f}ms")
        except Exception as exc:
            print(f"{symbol:<12} ERROR: {type(exc).__name__}: {exc}")
    print("\nIndicative only. Excludes inventory funding, transfer costs, market rules and real execution latency.")


def main():
    parser = argparse.ArgumentParser(description="Crypto Fighter cross-exchange arbitrage lab")
    parser.add_argument("--gui", action="store_true", help="launch the native desktop paper-trading GUI")
    parser.add_argument("--symbols", nargs="+", default=list(DEFAULT_SYMBOLS))
    parser.add_argument("--depth", type=int, default=20)
    parser.add_argument("--budget", type=float, default=10.0, help="quote budget per simulated buy leg")
    parser.add_argument("--fee-bps", type=float, default=10.0, help="assumed taker fee per leg, in basis points")
    parser.add_argument("--interval", type=float, default=1.5, help="refresh interval in seconds")
    parser.add_argument("--once", action="store_true", help="perform one text scan and exit")
    args = parser.parse_args()
    if args.depth < 1 or args.budget <= 0 or args.fee_bps < 0 or args.interval <= 0:
        parser.error("depth/budget/interval must be positive and fee-bps non-negative")
    if args.gui:
        from .gui import main as gui_main
        gui_main(args.symbols, args.depth, args.interval, args.fee_bps, args.budget)
        return
    while True:
        scan_once(args.symbols, args.depth, args.budget, args.fee_bps)
        if args.once:
            break
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
