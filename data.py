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


def sok(fras: str, antal: int = 8, typer=("EQUITY", "ETF")):
    """Söker på namn eller ticker. Returnerar lista med (ticker, namn, börs, börskod).
    typer: vilka slags tillgångar som tas med, t.ex. FUTURE (råvaror), INDEX, CRYPTOCURRENCY."""
    if not fras or not fras.strip():
        return []
    quotes = _safe(lambda: yf.Search(fras.strip(), max_results=antal).quotes, [])
    ut = []
    for q in quotes:
        if q.get("quoteType") is not None and q.get("quoteType") not in typer:
            continue
        namn = q.get("longname") or q.get("shortname") or q.get("symbol")
        ut.append((q.get("symbol"), namn, q.get("exchDisp") or q.get("exchange") or "", q.get("exchange") or ""))
    return ut


def _sok_traff(fras: str, exakt: bool = False):
    """Första träffen i Yahoos sökning (aktie, ETF eller fond). Med exakt=True bara samma ticker."""
    quotes = _safe(lambda: yf.Search(fras.strip(), max_results=6).quotes, []) or []
    for q in quotes:
        if q.get("quoteType") not in ("EQUITY", "ETF", "MUTUALFUND"):
            continue
        if exakt and (q.get("symbol") or "").upper() != fras.strip().upper():
            continue
        return q
    return None


def _fyll_info_fran_sok(info: dict, ticker: str) -> dict:
    """Yahoo nekar ibland bolagsinformation (HTTP 401/429). Då hämtas namn och sektor via sökningen."""
    if info.get("longName") or info.get("shortName"):
        return info
    q = _sok_traff(ticker, exakt=True)
    if not q:
        return info
    info = dict(info)
    info.setdefault("longName", q.get("longname") or q.get("shortname"))
    info.setdefault("shortName", q.get("shortname") or q.get("longname"))
    info.setdefault("sector", q.get("sectorDisp") or q.get("sector"))
    info.setdefault("industry", q.get("industryDisp") or q.get("industry"))
    info.setdefault("exchange", q.get("exchDisp") or q.get("exchange"))
    info.setdefault("quoteType", q.get("quoteType"))
    return info


def hamta_innehav(ticker: str, _forsok: int = 0) -> dict:
    """Det portföljen behöver för ett innehav: kurs, sektor, land, kurshistorik och utdelningar.
    Skriver man ett bolagsnamn (t.ex. NVIDIA) i stället för ticker letas rätt ticker upp."""
    t = yf.Ticker(ticker)
    info = _safe(lambda: t.info, {}) or {}
    fi = _safe(lambda: t.fast_info, None)
    hist = _df(lambda: t.history(period="1y", auto_adjust=False))
    pris = (_safe(lambda: float(fi.last_price)) if fi is not None else None) or info.get("currentPrice") \
        or info.get("regularMarketPrice") or (float(hist["Close"].iloc[-1]) if not hist.empty else None)

    if not pris and _forsok == 0:
        q = _sok_traff(ticker)
        if q and q.get("symbol") and q["symbol"].upper() != ticker.upper():
            d = hamta_innehav(q["symbol"], _forsok=1)
            d["ticker"] = ticker.upper()
            d["upplost"] = q["symbol"]
            return d

    info = _fyll_info_fran_sok(info, ticker)
    namn = info.get("shortName") or info.get("longName") or ticker.upper()
    return {
        "ticker": ticker.upper(), "pris": pris, "upplost": ticker.upper(),
        "valuta": info.get("currency") or (_safe(lambda: fi.currency) if fi is not None else None),
        "namn": namn,
        "sektor": info.get("sector") or ("Fond/ETF" if info.get("quoteType") in ("ETF", "MUTUALFUND") else "Okänd"),
        "bransch": info.get("industry") or "",
        "land": info.get("country") or "Okänt",
        "beta": info.get("beta"),
        "typ": info.get("quoteType"),
        "kurs": hist["Close"] if not hist.empty else pd.Series(dtype=float),
        "utdelningar": _safe(lambda: t.dividends, pd.Series(dtype=float)),
        "utdelning_info": info.get("dividendRate"),
    }


def kurs_historik(ticker: str) -> pd.DataFrame:
    """Dagliga kurser (Open, High, Low, Close) så långt bakåt som Yahoo har, utan tidszon."""
    hist = _df(lambda: yf.Ticker(ticker).history(period="max", auto_adjust=True))
    if hist.empty:
        return hist
    hist = hist[["Open", "High", "Low", "Close"]].dropna()
    idx = pd.DatetimeIndex(hist.index)
    hist.index = (idx.tz_localize(None) if idx.tz is not None else idx).normalize()
    return hist[~hist.index.duplicated(keep="last")]


def hamta_screening(ticker: str) -> dict:
    """Det screeningen behöver: 10 års kurser, rapporthistorik, årsrapporter och insynshandel (4 anrop)."""
    t = yf.Ticker(ticker)
    hist = _df(lambda: t.history(period="10y", auto_adjust=False))
    return {"ticker": ticker.upper(), "hist": hist, "ia": _df(lambda: t.income_stmt),
            "rapportdatum": _df(lambda: t.get_earnings_dates(limit=40)), "insiders": _df(lambda: t.insider_transactions)}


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

    d["info"] = _fyll_info_fran_sok(_safe(lambda: t.info, {}) or {}, ticker)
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
    # 40 rapporter ≈ 10 år, för historiskt P/E i Aktieanalys
    d["rapportdatum"] = _df(lambda: t.get_earnings_dates(limit=40))
    d["eps_trend"] = _df(lambda: t.eps_trend)
    d["nyheter"] = _safe(lambda: t.news, []) or []
    d["eps_prognos"] = _df(lambda: t.earnings_estimate)
    d["oms_prognos"] = _df(lambda: t.revenue_estimate)
    d["analytiker"] = _safe(lambda: dict(t.analyst_price_targets or {}), {}) or {}
    d["rekommendationer"] = _df(lambda: t.recommendations)

    # Amerikanska bolag: lång rapporthistorik från SEC (Yahoo har bara ca 5 kvartal och 4 år)
    d["sec"] = False
    if ar_usa(ticker, d["info"]):
        import sec
        s = sec.hamta(ticker)
        if s:
            for k in ("iq", "ia", "bq", "ba", "cq", "ca"):
                d[k] = sec.sla_ihop(d[k], s.get(k))
            d["sec"] = True
    return d


def ar_usa(ticker: str, info: dict | None = None) -> bool:
    t = ticker.upper()
    if "." in t or t.startswith("^") or "=" in t or t.endswith("-USD"):
        return False
    land = (info or {}).get("country")
    return land in (None, "", "United States") and (info or {}).get("quoteType", "EQUITY") == "EQUITY"


def kurser_batch(tickers: tuple, period: str = "3y") -> dict:
    """Kurser (OHLCV) för många aktier i ett fåtal anrop. Returnerar {ticker: DataFrame}."""
    ut = {}
    tickers = list(dict.fromkeys(tickers))
    for i in range(0, len(tickers), 80):
        del_ = tickers[i:i + 80]
        try:
            df = yf.download(del_, period=period, auto_adjust=True, group_by="ticker", threads=True, progress=False)
        except Exception:
            continue
        if df is None or df.empty:
            continue
        for t in del_:
            try:
                x = df[t] if isinstance(df.columns, pd.MultiIndex) else df
                x = x.dropna(subset=["Close"])
                if len(x) > 50:
                    idx = pd.DatetimeIndex(x.index)
                    x.index = (idx.tz_localize(None) if idx.tz is not None else idx).normalize()
                    ut[t] = x
            except Exception:
                pass
    return ut
