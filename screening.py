"""Screening: signaler, faktorbetyg och nyckeltal för en lista aktier.

Allt räknas med samma moduler som Aktieanalys (nyckeltal.py, betyg.py, fundamenta.py, indikatorer.py),
så att en aktie får samma siffror och betyg i båda vyerna.
"""
import pandas as pd

import betyg as BT
import fundamenta as F
import indikatorer as I
import nyckeltal as N
import signaler as SG


def _naiv(df):
    df = df.copy()
    idx = pd.DatetimeIndex(df.index)
    df.index = (idx.tz_localize(None) if idx.tz is not None else idx).normalize()
    return df


def rad(d: dict, index_kurs=None, sektor_kurs=None, sp500=None) -> dict:
    """En rad i screeningen. d = data.hamta(ticker)."""
    ut = {"ticker": d["ticker"], "ok": False}
    hist = d.get("hist")
    if hist is None or hist.empty or len(hist) < 220:
        return ut
    r = F.analysera(d)
    g = r["g"]
    s = BT.hjalptal(d, N.senaste(d))
    b = BT.alla(d, g, r, s, index_kurs)
    df = _naiv(hist[["Open", "High", "Low", "Close"]].dropna())
    l = I.lage(df)
    cd = I.candles(df, 5)
    info = d.get("info") or {}
    ut.update({
        "ok": True, "namn": g["namn"], "sektor": info.get("sector") or "Okänd", "borslista": BT.borslista(g),
        "valuta": g["valuta"], "pris": l["pris"], "mcap": g.get("mcap"),
        "betyg": {f: b[f]["varde"] for f in BT.FAKTORER},
        "nyckeltal": {k: s.get(k) for k in N.MATT},
        "stadium": l["stadium"], "avst50": l["avst50"], "avst200": l["avst200"], "rsi": l["rsi"],
        "till_stod": l["till_stod"], "candle_pos": bool(len(cd) and (cd["riktning"] == "Positiv").any()),
        "insiderkop": r["insiders"]["kop"],
    })
    ut["signaler"] = SG.berakna(d, index_kurs, sektor_kurs, sp500)
    ut["poang"], ut["n_signaler"] = SG.poang(ut["signaler"])
    return ut


def klarar_signaler(r: dict, krav: list, min_poang: int | None = None) -> bool:
    """Alla krävda signaler gröna och signalpoängen minst min_poang."""
    if any(r["signaler"].get(k, {}).get("status") != 1 for k in krav):
        return False
    return min_poang is None or r["poang"] >= min_poang


def klarar_betyg(r: dict, minsta: dict) -> bool:
    """Klarar aktien alla minimibetyg? Saknat betyg räknas som underkänt när en gräns är satt."""
    for f, gr in minsta.items():
        if gr and (r["betyg"].get(f) is None or r["betyg"][f] < gr):
            return False
    return True


def teknisk_rad(ticker: str, df: pd.DataFrame, index_kurs=None, namn: str = "") -> dict:
    """Snabb teknisk rad från enbart kurser – används för hela marknaden."""
    ut = {"ticker": ticker, "namn": namn or ticker, "ok": False}
    if df is None or len(df) < 260:
        return ut
    sig = SG.berakna({"hist": df}, index_kurs)
    c = df["Close"].dropna()
    idx = None
    if index_kurs is not None and len(index_kurs):
        idx = SG._c(index_kurs)
    tr, _ = BT.trend(c)
    rk, _ = BT.risk(c, idx)
    p, n = SG.poang_for(sig, SG.TEKNISKA)
    ut.update({"ok": True, "pris": float(c.iloc[-1]), "signaler": sig, "poang": p, "n_signaler": n,
               "trend": tr, "risk": rk, "rsi": sig["rsi"]["varde"], "m1": SG._avk(c, 21), "m3": SG._avk(c, 63),
               "macd_over": sig["macd"].get("over"), "macd_korsupp": sig["macd"].get("korsupp")})
    return ut
