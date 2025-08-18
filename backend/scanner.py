# scanner.py
import asyncio, json, time, requests, websockets
from collections import defaultdict, deque
from threading import Thread, Lock
import math
COINGECKO_BASE = "https://api.coingecko.com/api/v3"
BINANCE_WS_BASE = "wss://stream.binance.com:9443/stream?streams={streams}"
BINANCE_DEPTH_API = "https://api.binance.com/api/v3/depth"
PER_PAGE=250
MAX_PAGES=4

class Scanner:
    def __init__(self, max_price_inr=5.0, batch_size=100):
        self.max_price_inr = max_price_inr
        self.batch_size = batch_size
        self.tracked = []
        self.candles = defaultdict(lambda: deque(maxlen=200))
        self.whale_alerts = defaultdict(list)
        self.candles_lock = Lock()
        self.whale_lock = Lock()
        self._stop = False
        self._threads = []

    def fetch_low_price_symbols(self):
        symbols=[]
        for page in range(1, MAX_PAGES+1):
            try:
                r = requests.get(f"{COINGECKO_BASE}/coins/markets",
                                 params={"vs_currency":"inr","order":"market_cap_desc","per_page":PER_PAGE,"page":page}, timeout=10)
                r.raise_for_status()
                data=r.json()
            except Exception as e:
                print("CoinGecko error:",e); break
            if not data: break
            for coin in data:
                price=coin.get("current_price"); sym=coin.get("symbol","")
                if sym and price is not None:
                    try:
                        if 0 < float(price) <= float(self.max_price_inr):
                            symbols.append(sym.lower()+"usdt")
                    except: continue
        seen=set(); out=[]
        for s in symbols:
            if s not in seen: seen.add(s); out.append(s)
        self.tracked = out
        return out

    def check_orderbook(self, sym):
        try:
            r = requests.get(BINANCE_DEPTH_API, params={"symbol":sym.upper(),"limit":100}, timeout=5)
            r.raise_for_status(); data=r.json()
            bids=data.get("bids",[]); asks=data.get("asks",[])
            if not bids or not asks: return None
            largest_bid=max(float(b[1]) for b in bids); largest_ask=max(float(a[1]) for a in asks)
            return {"largest_bid":largest_bid, "largest_ask":largest_ask}
        except:
            return None

    def detect_whale(self, sym):
        with self.candles_lock:
            dq = self.candles.get(sym)
            if not dq or len(dq) < 2: return
            last = dq[-1]; prev = dq[-2]
            try:
                prev_c = float(prev["close"]); last_c = float(last["close"])
            except: return
            if math.isclose(prev_c, 0.0): return
            price_change = ((last_c - prev_c)/prev_c)*100.0
            vols = [float(c["volume"]) for c in list(dq)[-20:]] if len(dq)>=1 else []
            avg_vol = sum(vols)/len(vols) if vols else 0.0
            vol_spike = (float(last["volume"]) >= 5*avg_vol) if avg_vol>0 else False
            if price_change >= 10.0 and vol_spike:
                ob = self.check_orderbook(sym)
                alert = {"time": int(time.time()), "price_change": round(price_change,2),
                         "last_close": last_c, "prev_close": prev_c, "last_vol": last["volume"],
                         "avg_vol": round(avg_vol,6), "orderbook": ob}
                with self.whale_lock:
                    self.whale_alerts[sym].append(alert)

    def compute_hikes_for(self, sym):
        out = {"1m":None,"10m":None,"20m":None,"30m":None,"60m":None}
        with self.candles_lock:
            dq = self.candles.get(sym)
            if not dq or len(dq)==0: return out
            latest = float(dq[-1]["close"])
            def pct(n):
                if len(dq) <= n: return None
                past = float(dq[-1-n]["close"])
                if math.isclose(past,0.0): return None
                return round(((latest - past)/past)*100.0,2)
            out["1m"]=pct(1); out["10m"]=pct(10); out["20m"]=pct(20); out["30m"]=pct(30); out["60m"]=pct(60)
        return out

    def get_prices_snapshot(self):
        out={}
        with self.candles_lock:
            for s,dq in self.candles.items():
                if dq: out[s]=dq[-1]
        return out

    def get_hikes_report(self):
        report={}
        for s in self.tracked:
            report[s]=self.compute_hikes_for(s)
        return report

    def get_whale_alerts(self):
        with self.whale_lock:
            return {k:list(v) for k,v in self.whale_alerts.items() if v}

    async def _ws_batch(self, symbols_batch):
        streams = "/".join([s + "@kline_1m" for s in symbols_batch])
        url = BINANCE_WS_BASE.format(streams=streams)
        backoff=1
        while not self._stop:
            try:
                async with websockets.connect(url, ping_interval=20, ping_timeout=10) as ws:
                    backoff=1
                    async for raw in ws:
                        try:
                            msg=json.loads(raw)
                        except:
                            continue
                        data = msg.get("data",{})
                        k = data.get("k")
                        if not k: continue
                        sym = k.get("s","").lower()
                        is_closed = bool(k.get("x", False))
                        candle = {"t":int(k.get("t",0)),"T":int(k.get("T",0)),
                                  "open":float(k.get("o",0)),"close":float(k.get("c",0)),
                                  "high":float(k.get("h",0)),"low":float(k.get("l",0)),
                                  "volume":float(k.get("v",0)),"is_closed":is_closed}
                        if is_closed:
                            with self.candles_lock:
                                self.candles[sym].append(candle)
                            try:
                                self.detect_whale(sym)
                            except Exception as e:
                                print("whale detect err:",e)
            except Exception as e:
                print("WS batch error:", e, "reconnect in", backoff)
                await asyncio.sleep(backoff)
                backoff = min(30, backoff*2)

    def _start_batch_loop(self, batch):
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(self._ws_batch(batch))

    def start_all(self):
        syms = self.fetch_low_price_symbols()
        print("Tracking", len(syms), "symbols")
        batches = [syms[i:i+self.batch_size] for i in range(0,len(syms),self.batch_size)]
        for b in batches:
            t = Thread(target=self._start_batch_loop, args=(b,), daemon=True)
            t.start()
            self._threads.append(t)
            time.sleep(0.2)

    def stop(self):
        self._stop = True
