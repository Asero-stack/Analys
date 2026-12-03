"""Screening/filter: räknar fram alla variabler för en lista aktier och avgör vilka filter de klarar."""
import numpy as np
import pandas as pd

import fundamenta as F
import indikatorer as I
import vardering as V


def _naiv(df):
    df = df.copy()
    idx = pd.DatetimeIndex(df.index)
    df.index = (idx.tz_localize(None) if idx.tz is not None else idx).normalize()
    return df


def rad(d: dict) -> dict:
    """En rad i screeningen för en aktie. d = data.hamta_screening(ticker)."""
    ut = {"ticker": d["ticker"], "ok": False}
    hist = d.get("hist")
    if hist is None or hist.empty or len(hist) < 220:
        return ut
    df = _naiv(hist[["Open", "High", "Low", "Close"]].dropna())
    l = I.lage(df)
    cd = I.candles(df, 5)
    ut.update({
        "ok": True, "pris": l["pris"], "stadium": l["stadium"], "avst50": l["avst50"], "avst200": l["avst200"],
        "rsi": l["rsi"], "till_stod": l["till_stod"], "till_mot": l["till_mot"],
        "candle_pos": bool(len(cd) and (cd["riktning"] == "Positiv").any()),
        "andring_1m": l["forandring_1m"],
    })
    # Fundamenta: omsättningstillväxt och marginalstabilitet
    ia = d.get("ia")
    rev = [F.v(ia, F.K["rev"], i) for i in range(4)] if ia is not None else []
    ebit = [F.v(ia, F.K["ebit"], i) for i in range(4)] if ia is not None else []
    par = [(r, e) for r, e in zip(rev, ebit) if r and e is not None]
    ut["oms_1"] = F.chg(rev[0], rev[1]) if len(rev) > 1 else None
    n = len([x for x in rev if x])
    ut["oms_3"] = F.cagr(rev[0], rev[n - 1], n - 1) if n >= 3 else ut["oms_1"]
    marg = [e / r for r, e in par]
    ut["marginal"] = float(np.mean(marg)) if marg else None
    ut["marginal_std"] = float(np.std(marg)) if len(marg) >= 3 else None
    # Insynshandel senaste 12 månaderna (finns främst för amerikanska bolag)
    ins = d.get("insiders")
    ut["insiderkop"] = None
    if ins is not None and not ins.empty:
        x = ins.copy()
        if "Start Date" in x.columns:
            x = x[pd.to_datetime(x["Start Date"], errors="coerce") > pd.Timestamp.now() - pd.Timedelta(days=365)]
        text = x.get("Text", pd.Series("", index=x.index)).fillna("").astype(str).str.lower()
        ut["insiderkop"] = int(text.str.contains("purchase|buy").sum())
    # Värdering: dagens P/E mot de senaste 5 årens zoner
    ut["zon"] = None
    try:
        eps = V.eps_rullande({"rapportdatum": d.get("rapportdatum", pd.DataFrame())})
        if not eps.empty and eps.iloc[-1] > 0:
            hist_pe = V.multipel_historik({"hist": hist}, eps)
            gr = V.zoner(hist_pe)
            if gr:
                ut["zon"] = V.zon_for(l["pris"] / float(eps.iloc[-1]), gr)
                ut["pe"] = l["pris"] / float(eps.iloc[-1])
    except Exception:
        pass
    return ut


FILTER = {
    "trend": ("Över SMA 200", "Trendfilter: kursen ligger över 200-dagars medelvärdet."),
    "stadium2": ("Stadium 2 (uppgång)", "Weinsteins stadium 2: stigande medelvärde och kursen över det."),
    "ej_rusat": ("Inte rusat", "Kursen ligger högst X % över 50-dagars medelvärdet."),
    "nara_stod": ("Nära stöd", "Kursen ligger högst X % över närmaste stöd."),
    "rsi": ("RSI under gräns", "RSI(14) under vald gräns – svacka i trenden."),
    "candle": ("Positiv candle", "Hammer eller bullish engulfing senaste 5 dagarna."),
    "omsattning": ("Stigande omsättning", "Omsättningen har vuxit minst X % per år."),
    "marginal": ("Stabil marginal", "Rörelsemarginalen har varierat högst X procentenheter mellan åren."),
    "insider": ("Insiderköp", "Minst ett insiderköp senaste 12 månaderna (data finns främst för USA)."),
    "vardering": ("Billig eller rimlig", "P/E ligger i zonen billig/attraktiv/rimlig jämfört med de senaste 5 åren."),
}


def klarar(r: dict, aktiva: dict) -> dict:
    """Vilka av de aktiva filtren aktien klarar. None = data saknas."""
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
        elif k == "omsattning":
            v = None if r.get("oms_3") is None else (r["oms_3"] >= gr and (r.get("oms_1") or 0) > 0)
        elif k == "marginal":
            v = None if r.get("marginal_std") is None else (r["marginal_std"] <= gr and (r.get("marginal") or 0) > 0)
        elif k == "insider":
            v = None if r.get("insiderkop") is None else r["insiderkop"] >= 1
        elif k == "vardering":
            v = None if r.get("zon") is None else r["zon"] <= 2
        else:
            v = None
        ut[k] = v
    return ut
