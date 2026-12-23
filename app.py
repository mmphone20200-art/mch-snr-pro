import os
from datetime import datetime, timezone
from typing import Any

import requests
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

app = FastAPI(title="MCH SNR PRO")
app.mount("/static", StaticFiles(directory="static"), name="static")

YAHOO_URL = "https://query1.finance.yahoo.com/v8/finance/chart/XAUUSD=X"

def fetch_chart(interval: str, range_: str = "1d") -> list[dict[str, float]]:
    headers = {"User-Agent": "Mozilla/5.0 MCH-SNR-PRO/2.0"}
    response = requests.get(
        YAHOO_URL,
        params={"interval": interval, "range": range_, "includePrePost": "true"},
        headers=headers,
        timeout=15,
    )
    response.raise_for_status()
    payload = response.json()
    result = payload.get("chart", {}).get("result")
    if not result:
        error = payload.get("chart", {}).get("error")
        raise ValueError(str(error or "Yahoo Finance returned no candle data"))
    item = result[0]
    timestamps = item.get("timestamp") or []
    quote = item.get("indicators", {}).get("quote", [{}])[0]
    candles = []
    for i, ts in enumerate(timestamps):
        vals = [quote.get(k, [None] * len(timestamps))[i] for k in ("open", "high", "low", "close")]
        if any(v is None for v in vals):
            continue
        candles.append({
            "time": int(ts),
            "open": float(vals[0]),
            "high": float(vals[1]),
            "low": float(vals[2]),
            "close": float(vals[3]),
        })
    if len(candles) < 60:
        raise ValueError("Not enough intraday candles received")
    return candles

def ema(values: list[float], period: int) -> float:
    alpha = 2 / (period + 1)
    value = values[0]
    for x in values[1:]:
        value = alpha * x + (1 - alpha) * value
    return value

def pivots(candles: list[dict[str, float]], window: int = 2):
    highs, lows = [], []
    for i in range(window, len(candles) - window):
        h, l = candles[i]["high"], candles[i]["low"]
        if all(h > candles[j]["high"] for j in range(i-window, i+window+1) if j != i):
            highs.append(h)
        if all(l < candles[j]["low"] for j in range(i-window, i+window+1) if j != i):
            lows.append(l)
    return highs, lows

def analyze() -> dict[str, Any]:
    # Yahoo Finance's public chart endpoint is an unofficial source; availability and
    # symbol coverage can change. This app never places trades.
    m5 = fetch_chart("5m", "1d")
    m15 = fetch_chart("15m", "5d")
    closes15 = [c["close"] for c in m15]
    closes5 = [c["close"] for c in m5]
    price = closes5[-1]
    fast15, slow15 = ema(closes15[-80:], 20), ema(closes15[-120:], 50)
    bias = "BULLISH" if fast15 > slow15 else "BEARISH" if fast15 < slow15 else "NEUTRAL"

    highs, lows = pivots(m5[-100:])
    support = max((x for x in lows if x < price), default=min(c["low"] for c in m5[-30:]))
    resistance = min((x for x in highs if x > price), default=max(c["high"] for c in m5[-30:]))

    recent = m5[-1]
    previous_high = max(c["high"] for c in m5[-6:-1])
    previous_low = min(c["low"] for c in m5[-6:-1])
    signal, reason = "NO SIGNAL", "چاوەڕوانی شکاندن و پشتڕاستکردنەوە"
    entry = sl = tp1 = tp2 = tp3 = None
    risk_reward = None

    # Simple confirmation: M15 EMA bias + M5 close beyond recent 5-candle range.
    if bias == "BULLISH" and recent["close"] > previous_high:
        signal, reason = "BUY", "M15 bullish و M5 شکاندنی سەرەوەی بازنەی پێشوو"
        entry = recent["close"]
        sl = min(recent["low"], support)
        risk = entry - sl
        if risk > 0:
            tp1, tp2, tp3 = entry + risk, entry + 2*risk, entry + 3*risk
            risk_reward = "1:1 / 1:2 / 1:3"
        else:
            signal, reason = "NO SIGNAL", "مەودای Stop Loss گونجاو نییە"
            entry = sl = tp1 = tp2 = tp3 = None
    elif bias == "BEARISH" and recent["close"] < previous_low:
        signal, reason = "SELL", "M15 bearish و M5 شکاندنی خوارەوەی بازنەی پێشوو"
        entry = recent["close"]
        sl = max(recent["high"], resistance)
        risk = sl - entry
        if risk > 0:
            tp1, tp2, tp3 = entry - risk, entry - 2*risk, entry - 3*risk
            risk_reward = "1:1 / 1:2 / 1:3"
        else:
            signal, reason = "NO SIGNAL", "مەودای Stop Loss گونجاو نییە"
            entry = sl = tp1 = tp2 = tp3 = None

    return {
        "provider": "Yahoo Finance public chart (XAUUSD=X)",
        "price": price, "bias": bias, "status": signal, "reason": reason,
        "support": support, "resistance": resistance,
        "entry": entry, "sl": sl, "tp1": tp1, "tp2": tp2, "tp3": tp3,
        "risk_reward": risk_reward or "—",
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "warning": "سەرچاوەی داتا فەرمی/گەرەنتی نییە؛ نرخی بروکەری تۆ لەوانەیە جیاواز بێت."
    }

@app.get("/")
def home():
    return FileResponse("static/index.html")

@app.get("/api/analyze")
def api_analyze():
    try:
        return analyze()
    except (requests.RequestException, ValueError, KeyError, IndexError) as exc:
        raise HTTPException(status_code=503, detail=f"داتای XAUUSD بەردەست نییە: {exc}")

@app.get("/health")
def health():
    return {"status": "ok"}
