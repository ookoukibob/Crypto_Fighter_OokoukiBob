from __future__ import annotations
import json,time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
from .arbitrage import scan_pair
from .market import DEFAULT_SYMBOLS,MarketDataService
from .paper import PaperBroker

WEB_DIR=Path(__file__).parent/"web"

class TradingApplication:
    """Stable application facade for GUI, CLI and a future MCP adapter."""
    def __init__(self,symbols=DEFAULT_SYMBOLS,depth=20,interval=1.5,fee_bps=10.0,quote_budget=10.0,database="data/paper_account.sqlite3"):
        self.symbols=tuple(symbols); self.depth=depth; self.interval=interval; self.fee_bps=fee_bps; self.quote_budget=quote_budget
        self.market=MarketDataService(self.symbols,depth,interval); self.paper=PaperBroker(database)
    def start(self): self.market.start()
    def stop(self): self.market.stop()
    def get_state(self):
        all_books,errors,updated=self.market.snapshot()
        now=time.time()
        books={k:b for k,b in all_books.items() if now-b.received_at<=5.0}
        opportunities=[]
        for symbol in self.symbols:
            a,b=books.get(("Binance",symbol)),books.get(("OKX",symbol))
            if a and b:
                for x in scan_pair(a,b,self.quote_budget,self.fee_bps/10000):
                    opportunities.append({"symbol":x.symbol,"buy_exchange":x.buy_exchange,"sell_exchange":x.sell_exchange,"base_quantity":x.base_quantity,"buy_vwap":x.buy_vwap,"sell_vwap":x.sell_vwap,"buy_notional":x.buy_notional,"sell_notional":x.sell_notional,"fees":x.buy_fee+x.sell_fee,"net_pnl":x.net_pnl,"net_return_pct":x.net_return_pct,"fetch_skew_ms":x.fetch_skew_ms})
        opportunities.sort(key=lambda x:x["net_pnl"],reverse=True)
        serialized=[]
        for (exchange,symbol),b in sorted(all_books.items()):
            serialized.append({"exchange":exchange,"symbol":symbol,"bid":b.bids[0][0],"ask":b.asks[0][0],"bid_size":b.bids[0][1],"ask_size":b.asks[0][1],"mid":(b.bids[0][0]+b.asks[0][0])/2,"received_at":b.received_at,"age_ms":max(0,(now-b.received_at)*1000)})
        complete=all((venue,symbol) in books for venue in ("Binance","OKX") for symbol in self.symbols)
        account=self.paper.state(books) if complete else {"initialized":False,"initial_equity":0,"equity":0,"unrealized_and_mark_to_market_pnl":0,"realized_edge_pnl":0,"trade_count":0,"balances":[],"trades":[]}
        return {"ok":True,"updated_at":updated,"symbols":list(self.symbols),"fee_bps_per_leg":self.fee_bps,"quote_budget":self.quote_budget,"books":serialized,"opportunities":opportunities,"account":account,"errors":errors}
    def execute_paper_trade(self,symbol,buy_exchange,sell_exchange,budget):
        books,_,_=self.market.snapshot(); now=time.time()
        books={k:b for k,b in books.items() if now-b.received_at<=5.0}
        buy=books.get((buy_exchange,symbol)); sell=books.get((sell_exchange,symbol))
        if not buy or not sell: raise ValueError("No complete fresh order book for this route")
        return self.paper.execute(buy,sell,float(budget),self.fee_bps/10000)
    def reset_paper_account(self,seed_quote=None,seed_inventory_quote=None):
        books,_,_=self.market.snapshot(); now=time.time()
        books={k:b for k,b in books.items() if now-b.received_at<=5.0}
        if not all((venue,symbol) in books for venue in ("Binance","OKX") for symbol in self.symbols):
            raise RuntimeError("Waiting for a complete fresh market-data snapshot")
        return self.paper.reset(books,seed_quote,seed_inventory_quote)

def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        server_version="Crypto Fighter/0.2"
        def log_message(self,fmt,*args): print("[gui] "+fmt%args)
        def send_json(self,status,payload):
            body=json.dumps(payload,ensure_ascii=False).encode()
            self.send_response(status); self.send_header("Content-Type","application/json; charset=utf-8"); self.send_header("Content-Length",str(len(body))); self.send_header("Cache-Control","no-store"); self.send_header("X-Content-Type-Options","nosniff"); self.end_headers(); self.wfile.write(body)
        def do_GET(self):
            path=urlparse(self.path).path
            if path=="/api/state": return self.send_json(200,app.get_state())
            if path=="/api/health": return self.send_json(200,{"ok":True,"service":"crypto-fighter"})
            assets={"/":("index.html","text/html; charset=utf-8"),"/app.css":("app.css","text/css; charset=utf-8"),"/app.js":("app.js","text/javascript; charset=utf-8")}
            if path in assets:
                name,mime=assets[path]
                try: body=(WEB_DIR/name).read_bytes()
                except OSError: return self.send_json(404,{"error":"GUI asset missing"})
                self.send_response(200); self.send_header("Content-Type",mime); self.send_header("Content-Length",str(len(body))); self.send_header("Cache-Control","no-store"); self.end_headers(); self.wfile.write(body); return
            self.send_json(404,{"error":"Not found"})
        def do_POST(self):
            try:
                length=int(self.headers.get("Content-Length","0"))
                if length>16384: raise ValueError("Request body too large")
                body=json.loads(self.rfile.read(length).decode() or "{}")
                path=urlparse(self.path).path
                if path=="/api/trade":
                    result=app.execute_paper_trade(body["symbol"],body["buy_exchange"],body["sell_exchange"],body["budget"])
                    return self.send_json(200,{"ok":True,"trade":result})
                if path=="/api/reset":
                    result=app.reset_paper_account(body.get("seed_quote"),body.get("seed_inventory_quote"))
                    return self.send_json(200,{"ok":True,"account":result})
                return self.send_json(404,{"error":"Not found"})
            except (KeyError,TypeError,ValueError,RuntimeError) as exc: return self.send_json(400,{"ok":False,"error":str(exc)})
            except Exception as exc: return self.send_json(500,{"ok":False,"error":f"{type(exc).__name__}: {exc}"})
    return Handler

def run_server(host="127.0.0.1",port=8765,symbols=DEFAULT_SYMBOLS,depth=20,interval=1.5,fee_bps=10.0,quote_budget=10.0):
    app=TradingApplication(symbols,depth,interval,fee_bps,quote_budget); app.start()
    server=ThreadingHTTPServer((host,port),make_handler(app))
    print(f"Crypto Fighter Paper Terminal: http://{host}:{port}")
    print("Public market data only · paper trading only · no private keys or real orders")
    try: server.serve_forever()
    except KeyboardInterrupt: print("\\nShutting down…")
    finally: server.shutdown(); server.server_close(); app.stop()
