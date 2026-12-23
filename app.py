import os, math
from typing import List, Dict, Any
import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

load_dotenv()
ENV = os.getenv("OANDA_ENV", "practice").lower()
TOKEN = os.getenv("OANDA_TOKEN", "")
ACCOUNT = os.getenv("OANDA_ACCOUNT_ID", "")
INSTRUMENT = os.getenv("OANDA_INSTRUMENT", "XAU_USD")
BASE = "https://api-fxtrade.oanda.com" if ENV == "live" else "https://api-fxpractice.oanda.com"

app = FastAPI(title="MCH SNR PRO AUTO", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory="static"), name="static")

async def candles(granularity: str, count: int = 160):
    if not TOKEN or not ACCOUNT:
        raise HTTPException(503, "OANDA API credentials are not configured on the server.")
    url = f"{BASE}/v3/instruments/{INSTRUMENT}/candles"
    headers = {"Authorization": f"Bearer {TOKEN}"}
    params = {"granularity": granularity, "count": count, "price": "M"}
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.get(url, headers=headers, params=params)
    if r.status_code != 200:
        raise HTTPException(r.status_code, "OANDA API request failed. Check account, token, environment and instrument.")
    payload = r.json()
    return [
        {"t": c["time"], "o": float(c["mid"]["o"]), "h": float(c["mid"]["h"]),
         "l": float(c["mid"]["l"]), "c": float(c["mid"]["c"])}
        for c in payload.get("candles", []) if c.get("complete") and c.get("mid")
    ]

def ema(values, period):
    if not values: return []
    alpha = 2/(period+1)
    out=[values[0]]
    for v in values[1:]: out.append(alpha*v+(1-alpha)*out[-1])
    return out

def pivots(data, left=3, right=3):
    highs, lows = [], []
    for i in range(left, len(data)-right):
        hi=data[i]["h"]; lo=data[i]["l"]
        if all(hi > data[j]["h"] for j in range(i-left,i+right+1) if j != i):
            highs.append((i,hi))
        if all(lo < data[j]["l"] for j in range(i-left,i+right+1) if j != i):
            lows.append((i,lo))
    return highs, lows

def analyze(m15, m5):
    if len(m15)<50 or len(m5)<50:
        return {"status":"WAITING FOR DATA","reason":"Not enough completed candles yet."}
    c15=[x["c"] for x in m15]; c5=[x["c"] for x in m5]
    e20=ema(c15,20); e50=ema(c15,50)
    bias="bull" if e20[-1]>e50[-1] and c15[-1]>e20[-1] else "bear" if e20[-1]<e50[-1] and c15[-1]<e20[-1] else "neutral"
    highs,lows=pivots(m15)
    if not highs or not lows: return {"status":"NO SIGNAL","reason":"Swing points are not clear."}
    resistance=highs[-1][1]; support=lows[-1][1]
    # Confirmation: closed M5 candle closes through previous local swing, with candle direction aligned.
    h5,l5=pivots(m5)
    last=m5[-1]; prev=m5[-2]
    bull_bos=bool(h5 and last["c"]>h5[-1][1] and last["c"]>last["o"])
    bear_bos=bool(l5 and last["c"]<l5[-1][1] and last["c"]<last["o"])
    # Retest proximity uses recent M5 ATR proxy; avoids arbitrary fixed pip distances.
    recent=m5[-14:]
    ranges=[x["h"]-x["l"] for x in recent]
    avg_range=sum(ranges)/len(ranges)
    near_support=abs(last["c"]-support) <= max(avg_range*2.0, 0.01)
    near_resistance=abs(last["c"]-resistance) <= max(avg_range*2.0, 0.01)
    side=None
    if bias=="bull" and bull_bos and near_support: side="BUY"
    if bias=="bear" and bear_bos and near_resistance: side="SELL"
    if not side:
        return {"status":"NO SIGNAL","bias":bias.upper(),"price":last["c"],"support":support,"resistance":resistance,
                "reason":"M15 trend + M5 structure + SNR proximity are not all confirmed."}
    entry=last["c"]
    risk=max(avg_range*1.5, abs(entry-support)*0.15 if side=="BUY" else abs(resistance-entry)*0.15, 0.01)
    sl=entry-risk if side=="BUY" else entry+risk
    sign=1 if side=="BUY" else -1
    return {"status":side,"bias":bias.upper(),"price":entry,"support":support,"resistance":resistance,
            "entry":entry,"sl":sl,"tp1":entry+sign*risk,"tp2":entry+sign*risk*2,
            "tp3":entry+sign*risk*3,"risk_reward":"1:1 / 1:2 / 1:3",
            "reason":"M15 bias and closed M5 structure confirmation aligned. Verify spread and chart before acting."}

@app.get("/", response_class=HTMLResponse)
async def home():
    with open("static/index.html", encoding="utf-8") as f: return f.read()

@app.get("/api/analyze")
async def api_analyze():
    try:
        m15, m5 = await candles("M15"), await candles("M5")
        result=analyze(m15,m5)
        result["instrument"]=INSTRUMENT
        result["source"]="OANDA v20"
        result["updated"]=m5[-1]["t"] if m5 else None
        return result
    except HTTPException: raise
    except Exception as e:
        raise HTTPException(500, "Analysis service error.")
