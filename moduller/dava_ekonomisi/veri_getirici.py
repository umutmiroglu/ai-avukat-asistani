"""
Jussi — Dava Ekonomisi: Piyasa Veri Getirici

Yahoo Finance (BIST100, Altın, Gümüş, USDTRY) + Binance/Kraken (BTC) verilerini
in-memory cache ile çeker. CAGR hesaplar, USD bazlı varlıkları TRY'ye çevirir.
"""

from __future__ import annotations

import concurrent.futures
import math
import time
from typing import Any

import httpx

YAHOO_BASE  = "https://query1.finance.yahoo.com/v8/finance/chart"
BINANCE_BASE = "https://api.binance.com/api/v3"
KRAKEN_BASE  = "https://api.kraken.com/0/public"
UA = "Mozilla/5.0 (compatible; Jussi/1.0)"

_cache: dict[str, dict[str, Any]] = {}
_TTL = {"spot": 300, "cagr": 3600}


def _cache_get(key: str, ttl: int) -> Any | None:
    entry = _cache.get(key)
    if entry and time.time() - entry["ts"] < ttl:
        return entry["data"]
    return None


def _cache_set(key: str, data: Any) -> None:
    _cache[key] = {"data": data, "ts": time.time()}


def yahoo_cagr(ticker: str, yil: int = 10) -> dict[str, Any]:
    key = f"yahoo:{ticker}:{yil}"
    if cached := _cache_get(key, _TTL["cagr"]):
        return cached

    url = f"{YAHOO_BASE}/{ticker}?range={yil}y&interval=1mo&events=history"
    r = httpx.get(url, headers={"User-Agent": UA}, timeout=10)
    r.raise_for_status()

    result = r.json()["chart"]["result"][0]
    closes = [v for v in result["indicators"]["quote"][0]["close"]
              if v is not None and math.isfinite(v)]

    if len(closes) < 12:
        raise ValueError(f"{ticker}: yeterli veri yok ({len(closes)} nokta)")

    first, last = closes[0], closes[-1]
    cagr = (math.pow(last / first, 1 / yil) - 1) * 100

    data: dict[str, Any] = {"cagr": round(cagr, 2), "first": first, "last": last, "points": len(closes)}
    _cache_set(key, data)
    return data


def _usdtry_spot() -> float:
    url = f"{YAHOO_BASE}/USDTRY=X?interval=1d&range=5d"
    r = httpx.get(url, headers={"User-Agent": UA}, timeout=8)
    r.raise_for_status()
    closes = r.json()["chart"]["result"][0]["indicators"]["quote"][0]["close"]
    rate = next((v for v in reversed(closes) if v is not None), None)
    if rate is None:
        raise ValueError("USDTRY spot bulunamadı")
    return rate


def btc_spot() -> dict[str, Any]:
    if cached := _cache_get("btc:spot", _TTL["spot"]):
        return cached

    r = httpx.get(f"{BINANCE_BASE}/ticker/price?symbol=BTCUSDT", timeout=8)
    r.raise_for_status()
    btc_usdt = float(r.json()["price"])
    usd_try = _usdtry_spot()

    data = {"price": round(btc_usdt * usd_try)}
    _cache_set("btc:spot", data)
    return data


def btc_cagr() -> dict[str, Any]:
    if cached := _cache_get("btc:cagr", _TTL["cagr"]):
        return cached

    # Kraken haftalık OHLC (interval=10080 dk)
    r = httpx.get(f"{KRAKEN_BASE}/OHLC?pair=XBTUSD&interval=10080", timeout=15)
    r.raise_for_status()
    kraken = r.json()
    if kraken.get("error"):
        raise ValueError(f"Kraken: {kraken['error']}")

    raw_ohlc = kraken["result"].get("XXBTZUSD", [])
    btc_pts = [(k[0] * 1000, float(k[4])) for k in raw_ohlc]  # (ts_ms, close_USD)

    if len(btc_pts) < 52:
        raise ValueError(f"Yetersiz BTC geçmişi ({len(btc_pts)} hafta)")

    # Aylık USDTRY
    url = f"{YAHOO_BASE}/USDTRY=X?interval=1mo&range=10y"
    r_fx = httpx.get(url, headers={"User-Agent": UA}, timeout=10)
    r_fx.raise_for_status()
    fx_result = r_fx.json()["chart"]["result"][0]
    usdtry_monthly = [
        (t * 1000, c)
        for t, c in zip(fx_result["timestamp"], fx_result["indicators"]["quote"][0]["close"])
        if c is not None
    ]

    if len(usdtry_monthly) < 10:
        raise ValueError("Yetersiz USDTRY geçmişi")

    def closest_rate(ts_ms: int) -> float:
        return min(usdtry_monthly, key=lambda x: abs(x[0] - ts_ms))[1]

    btc_try = [(ts, price * closest_rate(ts)) for ts, price in btc_pts]
    first_ts, first_p = btc_try[0]
    last_ts, last_p   = btc_try[-1]

    MS_PER_YEAR = 365.25 * 24 * 3600 * 1000
    years = (last_ts - first_ts) / MS_PER_YEAR

    if years < 4:
        raise ValueError(f"Yeterli geçmiş yok ({years:.1f} yıl)")

    cagr = (math.pow(last_p / first_p, 1 / years) - 1) * 100
    data = {
        "cagr": round(cagr, 2),
        "first": round(first_p),
        "last": round(last_p),
        "years": round(years, 2),
        "points": len(btc_try),
        "source": "kraken+yahoo",
    }
    _cache_set("btc:cagr", data)
    return data


def tum_oranlari_getir() -> dict[str, Any]:
    """BIST100, Altın, Gümüş, USDTRY, BTC verilerini paralel çeker."""
    gorevler: dict[str, Any] = {
        "bist":      lambda: yahoo_cagr("XU100.IS"),
        "altin_usd": lambda: yahoo_cagr("GC=F"),
        "gumus_usd": lambda: yahoo_cagr("SI=F"),
        "usdtry":    lambda: yahoo_cagr("USDTRY=X"),
        "btc":       btc_cagr,
        "btc_spot":  btc_spot,
    }

    veriler: dict[str, Any] = {}
    hatalar: dict[str, str] = {}

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        futures = {ex.submit(fn): key for key, fn in gorevler.items()}
        for fut in concurrent.futures.as_completed(futures):
            key = futures[fut]
            try:
                veriler[key] = fut.result()
            except Exception as e:
                hatalar[key] = str(e)

    # USD varlıkları TRY'ye çevir
    if "usdtry" in veriler:
        fx = veriler["usdtry"]["cagr"] / 100
        for usd_key, try_key in [("altin_usd", "altin"), ("gumus_usd", "gumus")]:
            if usd_key in veriler:
                usd_cagr = veriler[usd_key]["cagr"] / 100
                veriler[try_key] = {"cagr": round(((1 + usd_cagr) * (1 + fx) - 1) * 100, 2)}

    return {"veriler": veriler, "hatalar": hatalar}
