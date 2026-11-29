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
