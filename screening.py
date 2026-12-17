"""Screening: faktorbetyg, nyckeltal och swingfilter för en lista aktier.

Allt räknas med samma moduler som Aktieanalys (nyckeltal.py, betyg.py, fundamenta.py, indikatorer.py),
så att en aktie får samma siffror och betyg i båda vyerna.
"""
import pandas as pd

import betyg as BT
import fundamenta as F
import indikatorer as I
import nyckeltal as N


def _naiv(df):
    df = df.copy()
    idx = pd.DatetimeIndex(df.index)
    df.index = (idx.tz_localize(None) if idx.tz is not None else idx).normalize()
    return df


def rad(d: dict, index_kurs=None) -> dict:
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
    return ut


SWINGFILTER = {
    "trend": ("Över SMA 200", "Trendfilter: kursen ligger över 200-dagars medelvärdet."),
    "stadium2": ("Stadium 2 (uppgång)", "Weinsteins stadium 2: stigande medelvärde och kursen över det."),
    "ej_rusat": ("Inte rusat", "Kursen ligger högst X % över 50-dagars medelvärdet."),
    "nara_stod": ("Nära stöd", "Kursen ligger högst X % över närmaste stöd."),
    "rsi": ("RSI under gräns", "RSI(14) under vald gräns – svacka i trenden."),
    "candle": ("Positiv candle", "Hammer eller bullish engulfing senaste 5 dagarna."),
    "insider": ("Insiderköp", "Minst ett insiderköp senaste 12 månaderna (data finns främst för USA)."),
}


def klarar(r: dict, aktiva: dict) -> dict:
    """Vilka av de aktiva swingfiltren aktien klarar. None = data saknas."""
    ut = {}
    for k, gr in aktiva.items():
        if k == "trend":
            v = None if r.get("avst200") is None else r["avst200"] > 0
        elif k == "stadium2":
            v = None if r.get("stadium") is None else r["stadium"] == 2
        elif k == "ej_rusat":
            v = None if r.get("avst50") is None else r["avst50"] <= gr
        elif k == "nara_stod":
            v = None if r.get("till_stod") is None else r["till_stod"] <= gr
        elif k == "rsi":
            v = None if r.get("rsi") is None else r["rsi"] < gr
        elif k == "candle":
            v = r.get("candle_pos")
        elif k == "insider":
            v = None if r.get("insiderkop") is None else r["insiderkop"] >= 1
        else:
            v = None
        ut[k] = v
    return ut


def klarar_betyg(r: dict, minsta: dict) -> bool:
    """Klarar aktien alla minimibetyg? Saknat betyg räknas som underkänt när en gräns är satt."""
    for f, gr in minsta.items():
        if gr and (r["betyg"].get(f) is None or r["betyg"][f] < gr):
            return False
    return True
