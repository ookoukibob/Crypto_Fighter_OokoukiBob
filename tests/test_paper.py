import time
import pytest
from crypto_fighter.models import OrderBook
from crypto_fighter.paper import PaperBroker

def make_book(exchange,symbol,bid,ask,received_at=None):
    return OrderBook(exchange,symbol,((bid,10.0),),((ask,10.0),),received_at or time.time())

def setup_broker(tmp_path):
    books={("Binance","BTC/USDT"):make_book("Binance","BTC/USDT",99,100),("OKX","BTC/USDT"):make_book("OKX","BTC/USDT",102,103)}
    broker=PaperBroker(tmp_path/"paper.sqlite3",1000,100); broker.initialize_if_needed(books)
    return broker,books

def test_paper_trade_updates_both_venue_wallets(tmp_path):
    broker,books=setup_broker(tmp_path)
    result=broker.execute(books[("Binance","BTC/USDT")],books[("OKX","BTC/USDT")],25,.001)
    state=broker.state(books)
    assert result["edge_pnl"]>0 and state["trade_count"]==1
    assert state["realized_edge_pnl"]==pytest.approx(result["edge_pnl"])
    balances={(x["exchange"],x["asset"]):x["amount"] for x in state["balances"]}
    assert balances[("Binance","USDT")]<1000 and balances[("OKX","USDT")]>1000

def test_rejects_insufficient_sell_inventory(tmp_path):
    broker,books=setup_broker(tmp_path)
    with broker._connect() as db: db.execute("UPDATE balances SET amount=0 WHERE exchange='OKX' AND asset='BTC'")
    with pytest.raises(ValueError,match="inventory"):
        broker.execute(books[("Binance","BTC/USDT")],books[("OKX","BTC/USDT")],25,.001)

def test_rejects_stale_books(tmp_path):
    broker,books=setup_broker(tmp_path); old=make_book("Binance","BTC/USDT",99,100,time.time()-20)
    with pytest.raises(ValueError,match="stale"):
        broker.execute(old,books[("OKX","BTC/USDT")],25,.001)
