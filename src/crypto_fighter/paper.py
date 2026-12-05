from __future__ import annotations
import sqlite3, threading, time
from pathlib import Path
from .models import OrderBook

def _buy_with_budget(asks, budget):
    remaining, quantity, spent = budget, 0.0, 0.0
    for price, available in asks:
        amount = min(remaining, price*available)
        if amount > 0:
            quantity += amount/price; spent += amount; remaining -= amount
        if remaining <= max(1e-9, budget*1e-10): break
    return None if remaining > max(1e-7, budget*1e-8) else (quantity, spent)

def _sell_quantity(bids, quantity):
    remaining, proceeds = quantity, 0.0
    for price, available in bids:
        amount = min(remaining, available)
        if amount > 0: proceeds += amount*price; remaining -= amount
        if remaining <= max(1e-12, quantity*1e-10): break
    return None if remaining > max(1e-10, quantity*1e-8) else proceeds

class PaperBroker:
    """Persistent local paper wallet and paired cross-exchange spot simulator."""
    def __init__(self, db_path="data/paper_account.sqlite3", seed_quote=100.0, seed_inventory_quote=10.0):
        self.db_path = Path(db_path); self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.seed_quote, self.seed_inventory_quote = float(seed_quote), float(seed_inventory_quote)
        self._lock = threading.RLock(); self._init_db()

    def _connect(self):
        db = sqlite3.connect(self.db_path, timeout=10); db.row_factory = sqlite3.Row; return db

    def _init_db(self):
        with self._connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS balances(exchange TEXT NOT NULL, asset TEXT NOT NULL, amount REAL NOT NULL, PRIMARY KEY(exchange,asset));
            CREATE TABLE IF NOT EXISTS trades(id INTEGER PRIMARY KEY AUTOINCREMENT,timestamp REAL NOT NULL,symbol TEXT NOT NULL,buy_exchange TEXT NOT NULL,sell_exchange TEXT NOT NULL,base_quantity REAL NOT NULL,buy_vwap REAL NOT NULL,sell_vwap REAL NOT NULL,buy_notional REAL NOT NULL,sell_notional REAL NOT NULL,fees REAL NOT NULL,edge_pnl REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);
            """)

    def _meta(self, db, key):
        row=db.execute("SELECT value FROM metadata WHERE key=?",(key,)).fetchone()
        return row["value"] if row else None

    def _set_meta(self, db, key, value):
        db.execute("INSERT INTO metadata(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(key,str(value)))

    @staticmethod
    def _asset(symbol): return symbol.split("/")[0]
    @staticmethod
    def _mid(book): return (book.bids[0][0]+book.asks[0][0])/2

    def initialize_if_needed(self, books):
        with self._lock, self._connect() as db:
            if self._meta(db,"initialized")=="1": return
            usable=[b for b in books.values() if b.symbol.endswith("/USDT")]
            if not usable: return
            exchanges=sorted({b.exchange for b in usable}); symbols=sorted({b.symbol for b in usable})
            for exchange in exchanges:
                db.execute("INSERT OR IGNORE INTO balances VALUES(?,?,?)",(exchange,"USDT",self.seed_quote))
                for symbol in symbols:
                    book=books.get((exchange,symbol))
                    if book:
                        db.execute("INSERT OR IGNORE INTO balances VALUES(?,?,?)",
                            (exchange,self._asset(symbol),self.seed_inventory_quote/self._mid(book)))
            equity=self._equity(db,books)
            self._set_meta(db,"initial_equity",equity); self._set_meta(db,"initialized","1")

    def _equity(self, db, books):
        rows=db.execute("SELECT exchange,asset,amount FROM balances").fetchall()
        prices={(ex,self._asset(sym)):self._mid(book) for (ex,sym),book in books.items()}
        return sum(r["amount"]*(1 if r["asset"]=="USDT" else prices.get((r["exchange"],r["asset"]),0)) for r in rows)

    def _balance(self,db,exchange,asset):
        row=db.execute("SELECT amount FROM balances WHERE exchange=? AND asset=?",(exchange,asset)).fetchone()
        return float(row["amount"]) if row else 0.0

    def _set_balance(self,db,exchange,asset,amount):
        db.execute("INSERT INTO balances VALUES(?,?,?) ON CONFLICT(exchange,asset) DO UPDATE SET amount=excluded.amount",(exchange,asset,amount))

    def execute(self,buy_book:OrderBook,sell_book:OrderBook,quote_budget:float,fee_rate:float,max_age_seconds=5.0,max_fetch_skew_ms=1500.0):
        if buy_book.exchange==sell_book.exchange: raise ValueError("Buy and sell venues must be different")
        if buy_book.symbol!=sell_book.symbol: raise ValueError("Books must describe the same market")
        if quote_budget<=0 or fee_rate<0: raise ValueError("Budget must be positive and fee rate cannot be negative")
        now=time.time()
        if now-buy_book.received_at>max_age_seconds or now-sell_book.received_at>max_age_seconds: raise ValueError("Market data is stale")
        skew=abs(buy_book.received_at-sell_book.received_at)*1000
        if skew>max_fetch_skew_ms: raise ValueError(f"Order-book fetch skew too high ({skew:.0f} ms)")
        buy_fill=_buy_with_budget(buy_book.asks,quote_budget)
        if buy_fill is None: raise ValueError("Insufficient visible ask depth")
        quantity,buy_notional=buy_fill
        sell_notional=_sell_quantity(sell_book.bids,quantity)
        if sell_notional is None: raise ValueError("Insufficient visible bid depth")
        asset=self._asset(buy_book.symbol); buy_fee=buy_notional*fee_rate; sell_fee=sell_notional*fee_rate
        total_cost=buy_notional+buy_fee; net_proceeds=sell_notional-sell_fee; edge=net_proceeds-total_cost
        with self._lock,self._connect() as db:
            if self._meta(db,"initialized")!="1": raise RuntimeError("Paper account is not initialized")
            cash=self._balance(db,buy_book.exchange,"USDT"); inventory=self._balance(db,sell_book.exchange,asset)
            if cash+1e-9<total_cost: raise ValueError(f"Insufficient virtual USDT on {buy_book.exchange}")
            if inventory+1e-12<quantity: raise ValueError(f"Insufficient virtual {asset} inventory on {sell_book.exchange}")
            self._set_balance(db,buy_book.exchange,"USDT",cash-total_cost)
            self._set_balance(db,buy_book.exchange,asset,self._balance(db,buy_book.exchange,asset)+quantity)
            self._set_balance(db,sell_book.exchange,asset,inventory-quantity)
            self._set_balance(db,sell_book.exchange,"USDT",self._balance(db,sell_book.exchange,"USDT")+net_proceeds)
            cur=db.execute("""INSERT INTO trades(timestamp,symbol,buy_exchange,sell_exchange,base_quantity,buy_vwap,sell_vwap,buy_notional,sell_notional,fees,edge_pnl) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                (now,buy_book.symbol,buy_book.exchange,sell_book.exchange,quantity,buy_notional/quantity,sell_notional/quantity,buy_notional,sell_notional,buy_fee+sell_fee,edge))
            trade_id=cur.lastrowid
        return {"trade_id":trade_id,"symbol":buy_book.symbol,"buy_exchange":buy_book.exchange,"sell_exchange":sell_book.exchange,"base_quantity":quantity,"buy_vwap":buy_notional/quantity,"sell_vwap":sell_notional/quantity,"buy_notional":buy_notional,"sell_notional":sell_notional,"fees":buy_fee+sell_fee,"edge_pnl":edge,"fetch_skew_ms":skew,"timestamp":now}

    def state(self,books):
        self.initialize_if_needed(books)
        with self._lock,self._connect() as db:
            balances=[dict(r) for r in db.execute("SELECT exchange,asset,amount FROM balances ORDER BY exchange,asset")]
            initial=self._meta(db,"initial_equity"); initial=float(initial) if initial else 0.0
            equity=self._equity(db,books) if initial else 0.0
            realized=float(db.execute("SELECT COALESCE(SUM(edge_pnl),0) total FROM trades").fetchone()["total"])
            trades=[dict(r) for r in db.execute("SELECT * FROM trades ORDER BY id DESC LIMIT 25")]
            count=db.execute("SELECT COUNT(*) n FROM trades").fetchone()["n"]
            return {"initialized":bool(initial),"seed_quote_per_exchange":self.seed_quote,"seed_inventory_quote_per_asset":self.seed_inventory_quote,"initial_equity":initial,"equity":equity,"unrealized_and_mark_to_market_pnl":equity-initial if initial else 0.0,"realized_edge_pnl":realized,"trade_count":count,"balances":balances,"trades":trades}

    def reset(self,books,seed_quote=None,seed_inventory_quote=None):
        if seed_quote is not None and seed_quote<=0:
            raise ValueError("Seed quote balance must be positive")
        if seed_inventory_quote is not None and seed_inventory_quote<0:
            raise ValueError("Seed inventory value cannot be negative")
        with self._lock,self._connect() as db:
            db.execute("DELETE FROM balances"); db.execute("DELETE FROM trades"); db.execute("DELETE FROM metadata")
        if seed_quote is not None: self.seed_quote=float(seed_quote)
        if seed_inventory_quote is not None: self.seed_inventory_quote=float(seed_inventory_quote)
        self.initialize_if_needed(books)
        return self.state(books)
