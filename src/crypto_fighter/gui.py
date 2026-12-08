"""Native desktop dashboard for Crypto Fighter."""
from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from datetime import datetime, timezone

from .market import DEFAULT_SYMBOLS
from .application import TradingApplication


def number(value, digits=4):
    return f"{float(value or 0):,.{digits}f}"


def money(value):
    value = float(value or 0)
    return ("-" if value < 0 else "") + "$" + f"{abs(value):,.2f}"


class CryptoFighterApp:
    def __init__(self, root, symbols=DEFAULT_SYMBOLS, depth=20, interval=1.5,
                 fee_bps=10.0, quote_budget=10.0, database="data/paper_account.sqlite3"):
        self.root = root
        self.app = TradingApplication(symbols, depth, interval, fee_bps, quote_budget, database)
        self.latest = None
        self.busy = False
        self.poll_id = None
        self.root.title("Crypto Fighter — Paper Trading Terminal")
        self.root.geometry("1420x900")
        self.root.minsize(1080, 700)
        self.root.configure(bg="#0b0e13")
        self._build()
        self.app.start()
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.refresh()

    def _build(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background="#111720")
        style.configure("TLabel", background="#111720", foreground="#d8e0ea")
        style.configure("TLabelframe", background="#111720", foreground="#93a4b8")
        style.configure("TLabelframe.Label", background="#111720", foreground="#93a4b8")
        style.configure("TButton", padding=(10, 7))
        style.configure("Treeview", background="#0c1119", fieldbackground="#0c1119",
                        foreground="#dbe3ed", rowheight=27, borderwidth=0)
        style.configure("Treeview.Heading", background="#202a37", foreground="#b8c5d5",
                        font=("TkDefaultFont", 9, "bold"), relief="flat")
        style.map("Treeview", background=[("selected", "#263b53")])
        style.configure("TEntry", fieldbackground="#0b1017", foreground="#f0f3f7")
        style.configure("TCombobox", fieldbackground="#0b1017", foreground="#f0f3f7")

        header = tk.Frame(self.root, bg="#080b10", height=64)
        header.pack(fill="x")
        tk.Label(header, text="CRYPTO FIGHTER", bg="#080b10", fg="#f2f5fa",
                 font=("TkDefaultFont", 17, "bold")).pack(side="left", padx=22, pady=15)
        tk.Label(header, text="CROSS-EXCHANGE ARBITRAGE LAB", bg="#080b10", fg="#8392a5",
                 font=("TkDefaultFont", 9)).pack(side="left", padx=8)
        self.connection = tk.Label(header, text="● CONNECTING", bg="#080b10", fg="#d7a84d",
                                   font=("TkDefaultFont", 9, "bold"))
        self.connection.pack(side="right", padx=22)

        main = ttk.Frame(self.root, padding=14)
        main.pack(fill="both", expand=True)
        metrics = ttk.Frame(main)
        metrics.pack(fill="x", pady=(0, 12))
        self.metric_vars = {}
        for key, title in [("equity", "PAPER EQUITY · USDT"), ("pnl", "TOTAL P&L · USDT"),
                           ("realized", "REALIZED EDGE · USDT"), ("trades", "PAPER TRADES")]:
            card = tk.Frame(metrics, bg="#171f2a", padx=16, pady=12,
                            highlightthickness=1, highlightbackground="#283444")
            card.pack(side="left", fill="both", expand=True, padx=(0, 8))
            tk.Label(card, text=title, bg="#171f2a", fg="#8494a8",
                     font=("TkDefaultFont", 8, "bold")).pack(anchor="w")
            var = tk.StringVar(value="—")
            self.metric_vars[key] = var
            tk.Label(card, textvariable=var, bg="#171f2a", fg="#edf2f8",
                     font=("TkDefaultFont", 20, "bold")).pack(anchor="w", pady=(5, 0))

        upper = ttk.Frame(main)
        upper.pack(fill="both", expand=True)
        left = ttk.Frame(upper)
        left.pack(side="left", fill="both", expand=True, padx=(0, 10))
        right = ttk.Frame(upper, width=390)
        right.pack(side="right", fill="y")
        right.pack_propagate(False)

        markets = ttk.LabelFrame(left, text="MARKET WATCH · BID / ASK", padding=8)
        markets.pack(fill="both", expand=True, pady=(0, 10))
        self.market_tree = self.tree(markets, [
            ("symbol", "MARKET", 120), ("venue", "VENUE", 110),
            ("bid", "BID", 140), ("ask", "ASK", 140), ("age", "AGE", 90)])
        self.market_tree.pack(fill="both", expand=True)

        opportunities = ttk.LabelFrame(left, text="CROSS-EXCHANGE OPPORTUNITIES · FEE-ADJUSTED", padding=8)
        opportunities.pack(fill="both", expand=True)
        self.opp_tree = self.tree(opportunities, [
            ("symbol", "MARKET", 100), ("buy", "BUY ON", 90), ("sell", "SELL ON", 90),
            ("buyv", "BUY VWAP", 105), ("sellv", "SELL VWAP", 105),
            ("pnl", "NET EDGE", 105), ("pct", "RETURN", 85)])
        self.opp_tree.pack(fill="both", expand=True)
        self.opp_tree.bind("<<TreeviewSelect>>", self.select_opportunity)

        trade = ttk.LabelFrame(right, text="PAPER EXECUTION", padding=12)
        trade.pack(fill="x", pady=(0, 10))
        self.symbol_var = tk.StringVar(value=self.app.symbols[0])
        self.buy_var = tk.StringVar(value="Binance")
        self.sell_var = tk.StringVar(value="OKX")
        self.budget_var = tk.StringVar(value=str(quote_budget))
        self._field(trade, "MARKET", ttk.Combobox(trade, textvariable=self.symbol_var,
                    values=self.app.symbols, state="readonly"))
        self._field(trade, "QUOTE BUDGET · USDT", ttk.Entry(trade, textvariable=self.budget_var))
        self._field(trade, "BUY ON", ttk.Combobox(trade, textvariable=self.buy_var,
                    values=("Binance", "OKX"), state="readonly"))
        self._field(trade, "SELL ON", ttk.Combobox(trade, textvariable=self.sell_var,
                    values=("Binance", "OKX"), state="readonly"))
        self.preview_var = tk.StringVar(value="Select a quoted route")
        tk.Label(trade, textvariable=self.preview_var, bg="#111720", fg="#a9c5dc",
                 wraplength=330, justify="left").pack(fill="x", pady=8)
        self.execute_button = ttk.Button(trade, text="EXECUTE PAPER TRADE", command=self.execute_trade)
        self.execute_button.pack(fill="x", pady=(4, 2))
        tk.Label(trade, text="Simulation only · no live orders or private keys",
                 bg="#111720", fg="#78899d", font=("TkDefaultFont", 8)).pack(anchor="w", pady=(7, 0))

        wallet = ttk.LabelFrame(right, text="VIRTUAL INVENTORY", padding=8)
        wallet.pack(fill="both", expand=True, pady=(0, 10))
        self.balance_tree = self.tree(wallet, [
            ("venue", "VENUE", 90), ("asset", "ASSET", 75),
            ("amount", "BALANCE", 100), ("value", "VALUE", 100)])
        self.balance_tree.pack(fill="both", expand=True)
        ttk.Button(right, text="Reset paper account…", command=self.reset_account).pack(fill="x")

        history = ttk.LabelFrame(main, text="EXECUTION LEDGER · LAST 25 FILLS", padding=8)
        history.pack(fill="both", expand=True, pady=(12, 0))
        self.history_tree = self.tree(history, [
            ("time", "UTC", 95), ("symbol", "MARKET", 100), ("route", "ROUTE", 170),
            ("qty", "QUANTITY", 120), ("buy", "BUY VWAP", 110), ("sell", "SELL VWAP", 110),
            ("fees", "FEES", 100), ("pnl", "EDGE P&L", 100)])
        self.history_tree.pack(fill="both", expand=True)
        self.status = tk.StringVar(value="Waiting for Binance and OKX public order books…")
        ttk.Label(self.root, textvariable=self.status, padding=(14, 7)).pack(fill="x")

    @staticmethod
    def tree(parent, columns):
        widget = ttk.Treeview(parent, columns=[item[0] for item in columns], show="headings", height=6)
        for key, title, width in columns:
            widget.heading(key, text=title)
            widget.column(key, width=width, minwidth=55, anchor="w" if key in ("symbol", "venue", "buy", "sell", "asset", "route", "time") else "e")
        return widget

    @staticmethod
    def _field(parent, label, widget):
        ttk.Label(parent, text=label).pack(anchor="w", pady=(7, 2))
        widget.pack(fill="x")

    @staticmethod
    def clear(tree):
        tree.delete(*tree.get_children())

    def refresh(self):
        try:
            state = self.app.get_state()
            self.latest = state
            self.connection.configure(text="● LIVE PUBLIC FEED", fg="#62c995")
            self.render(state)
            errors = state.get("errors") or {}
            stamp = state.get("updated_at")
            when = datetime.fromtimestamp(stamp, timezone.utc).strftime("%H:%M:%S UTC") if stamp else "syncing"
            self.status.set(f"Updated {when}  ·  {len(state['books'])} order books  ·  {len(errors)} feed errors  ·  assumed taker fee {state['fee_bps_per_leg']:.2f} bps / leg")
        except Exception as exc:
            self.connection.configure(text="● FEED ERROR", fg="#df7777")
            self.status.set(f"Refresh error: {type(exc).__name__}: {exc}")
        self.poll_id = self.root.after(max(500, int(self.app.interval * 1000)), self.refresh)

    def render(self, state):
        account = state["account"]
        self.metric_vars["equity"].set(money(account["equity"]) if account["initialized"] else "—")
        pnl = account["unrealized_and_mark_to_market_pnl"]
        self.metric_vars["pnl"].set(money(pnl) if account["initialized"] else "—")
        self.metric_vars["realized"].set(money(account["realized_edge_pnl"]) if account["initialized"] else "—")
        self.metric_vars["trades"].set(str(account["trade_count"]))

        self.clear(self.market_tree)
        for book in state["books"]:
            self.market_tree.insert("", "end", values=(
                book["symbol"], book["exchange"], number(book["bid"], 4),
                number(book["ask"], 4), f"{book['age_ms']:.0f} ms"))

        self.clear(self.opp_tree)
        for item in state["opportunities"]:
            self.opp_tree.insert("", "end", values=(
                item["symbol"], item["buy_exchange"], item["sell_exchange"],
                number(item["buy_vwap"], 5), number(item["sell_vwap"], 5),
                money(item["net_pnl"]), f"{item['net_return_pct']:.3f}%"))

        prices = {(b["exchange"], b["symbol"].split("/")[0]): b["mid"] for b in state["books"]}
        self.clear(self.balance_tree)
        for balance in account.get("balances", []):
            price = 1 if balance["asset"] == "USDT" else prices.get((balance["exchange"], balance["asset"]))
            value = money(balance["amount"] * price) if price is not None else "—"
            self.balance_tree.insert("", "end", values=(
                balance["exchange"], balance["asset"], number(balance["amount"], 8), value))

        self.clear(self.history_tree)
        for trade in account.get("trades", []):
            timestamp = datetime.fromtimestamp(trade["timestamp"], timezone.utc).strftime("%H:%M:%S")
            self.history_tree.insert("", "end", values=(
                timestamp, trade["symbol"], f"{trade['buy_exchange']} → {trade['sell_exchange']}",
                number(trade["base_quantity"], 8), number(trade["buy_vwap"], 5),
                number(trade["sell_vwap"], 5), money(trade["fees"]), money(trade["edge_pnl"])))

    def select_opportunity(self, _event=None):
        if not self.latest:
            return
        selected = self.opp_tree.selection()
        if not selected:
            return
        row = self.opp_tree.item(selected[0], "values")
        self.symbol_var.set(row[0])
        self.buy_var.set(row[1])
        self.sell_var.set(row[2])
        self.preview_var.set(f"{row[1]} → {row[2]} · {row[0]} · estimated net edge {row[5]}")

    def execute_trade(self):
        if self.busy:
            return
        if self.buy_var.get() == self.sell_var.get():
            messagebox.showerror("Invalid route", "Choose two different exchanges.")
            return
        try:
            budget = float(self.budget_var.get())
            if budget <= 0:
                raise ValueError("Quote budget must be positive.")
        except ValueError as exc:
            messagebox.showerror("Invalid budget", str(exc))
            return
        try:
            trade = self.app.execute_paper_trade(
                self.symbol_var.get(), self.buy_var.get(), self.sell_var.get(), budget)
            self.status.set(
                f"Paper fill #{trade['trade_id']} · {number(trade['base_quantity'], 8)} "
                f"{trade['symbol'].split('/')[0]} · net edge {money(trade['edge_pnl'])}")
            self.refresh_now()
        except Exception as exc:
            messagebox.showerror("Paper trade rejected", str(exc))

    def refresh_now(self):
        if self.poll_id:
            self.root.after_cancel(self.poll_id)
            self.poll_id = None
        self.refresh()

    def reset_account(self):
        if not messagebox.askyesno("Reset paper account",
                "Clear virtual balances and the trade ledger? This cannot be undone."):
            return
        try:
            self.app.reset_paper_account()
            self.refresh_now()
            self.status.set("Paper account reset.")
        except Exception as exc:
            messagebox.showerror("Reset unavailable", str(exc))

    def close(self):
        if self.poll_id:
            self.root.after_cancel(self.poll_id)
        self.app.stop()
        self.root.destroy()


def main(symbols=DEFAULT_SYMBOLS, depth=20, interval=1.5, fee_bps=10.0, quote_budget=10.0):
    root = tk.Tk()
    CryptoFighterApp(root, symbols=symbols, depth=depth, interval=interval,
                     fee_bps=fee_bps, quote_budget=quote_budget)
    root.mainloop()


if __name__ == "__main__":
    main()
