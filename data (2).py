"""Hämtar färsk data från Yahoo Finance via yfinance.

Allt hämtas på nytt varje gång (appen cachar i högst 15 minuter).
Varje del hämtas för sig, så att ett fel i en del inte stoppar resten.
"""
import datetime as dt

import pandas as pd
import yfinance as yf


def _safe(fn, default=None):
    try:
        val = fn()
        return default if val is None else val
    except Exception:
        return default


def _df(fn):
    val = _safe(fn, pd.DataFrame())
    return val if isinstance(val, pd.DataFrame) else pd.DataFrame()


def sok(fras: str, antal: int = 8):
    """Söker bolag på namn eller ticker. Returnerar lista med (ticker, namn, börs)."""
    if not fras or not fras.strip():
        return []
    quotes = _safe(lambda: yf.Search(fras.strip(), max_results=antal).quotes, [])
    ut = []
    for q in quotes:
        if q.get("quoteType") not in (None, "EQUITY"):
            continue
        namn = q.get("longname") or q.get("shortname") or q.get("symbol")
        ut.append((q.get("symbol"), namn, q.get("exchDisp") or q.get("exchange") or ""))
    return ut


def hamta_innehav(ticker: str) -> dict:
    """Det portföljen behöver för ett innehav: kurs, sektor, land, kurshistorik och utdelningar."""
    t = yf.Ticker(ticker)
    info = _safe(lambda: t.info, {}) or {}
    fi = _safe(lambda: t.fast_info, None)
    hist = _df(lambda: t.history(period="1y", auto_adjust=False))
    pris = (_safe(lambda: float(fi.last_price)) if fi is not None else None) or info.get("currentPrice") \
        or info.get("regularMarketPrice") or (float(hist["Close"].iloc[-1]) if not hist.empty else None)
    return {
        "ticker": ticker.upper(), "pris": pris,
        "valuta": info.get("currency") or (_safe(lambda: fi.currency) if fi is not None else None),
        "namn": info.get("shortName") or info.get("longName") or ticker.upper(),
        "sektor": info.get("sector") or ("Fond/ETF" if info.get("quoteType") in ("ETF", "MUTUALFUND") else "Okänd"),
        "bransch": info.get("industry") or "",
        "land": info.get("country") or "Okänt",
        "beta": info.get("beta"),
        "typ": info.get("quoteType"),
        "kurs": hist["Close"] if not hist.empty else pd.Series(dtype=float),
        "utdelningar": _safe(lambda: t.dividends, pd.Series(dtype=float)),
        "utdelning_info": info.get("dividendRate"),
    }


def valutakurs(fran: str, till: str) -> pd.Series:
    """Daglig växelkurs senaste året, t.ex. USD → SEK. Tom serie om det inte går."""
    if not fran or not till or fran == till:
        return pd.Series(dtype=float)
    hist = _df(lambda: yf.Ticker(f"{fran}{till}=X").history(period="1y"))
    return hist["Close"] if not hist.empty else pd.Series(dtype=float)


def hamta(ticker: str) -> dict:
    """Hämtar allt som analysen behöver för en aktie."""
    t = yf.Ticker(ticker)
    d = {"ticker": ticker.upper(), "hamtad": dt.datetime.now()}

    d["info"] = _safe(lambda: t.info, {}) or {}
    fi = _safe(lambda: t.fast_info, None)
    d["senaste_kurs"] = _safe(lambda: float(fi.last_price)) if fi is not None else None
    d["antal_aktier_fast"] = _safe(lambda: float(fi.shares)) if fi is not None else None

    # Årsrapporter och kvartalsrapporter
    d["ia"] = _df(lambda: t.income_stmt)
    d["ba"] = _df(lambda: t.balance_sheet)
    d["ca"] = _df(lambda: t.cashflow)
    d["iq"] = _df(lambda: t.quarterly_income_stmt)
    d["bq"] = _df(lambda: t.quarterly_balance_sheet)
    d["cq"] = _df(lambda: t.quarterly_cashflow)

    # Kurser, utdelningar, förväntningar, insiders
    d["hist"] = _df(lambda: t.history(period="10y", auto_adjust=False))
    d["utdelningar"] = _safe(lambda: t.dividends, pd.Series(dtype=float))
    d["insiders"] = _df(lambda: t.insider_transactions)
    # 40 rapporter ≈ 10 år, för historiskt P/E i vyn "Billig eller dyr?"
    d["rapportdatum"] = _df(lambda: t.get_earnings_dates(limit=40))
    d["eps_trend"] = _df(lambda: t.eps_trend)
    d["eps_prognos"] = _df(lambda: t.earnings_estimate)
    d["oms_prognos"] = _df(lambda: t.revenue_estimate)
    return d
