"""Faktorbetyg 1–5: Trend, Vinst, Kvalitet, Värdering, Risk och Fundamenta.

Varje betyg är ett viktat snitt av delbetyg. Ett delbetyg räknas fram ur ett nyckeltal med fyra
trösklar (mellan trösklarna interpoleras det, så att betygen får decimaler). Trösklarna är öppna
tumregler och kan justeras här. Alla nyckeltal kommer från nyckeltal.py och fundamenta.py.
"""
import math

import numpy as np
import pandas as pd

import vardering as V

FAKTORER = ["Trend", "Vinst", "Kvalitet", "Värdering", "Risk", "Fundamenta"]
BESKRIVNING = {
    "Trend": "Pristrend och momentum på kort, medellång och lång sikt. Störst vikt på den långsiktiga trenden – "
             "signaler fungerar bäst i linje med trenden, och på kort sikt är det mycket brus.",
    "Vinst": "Vinstutveckling, förändringar i analytikernas prognoser och hur hållbar vinsten är: kassaflöde från "
             "kärnverksamheten och effektivitet väger upp, engångsposter och periodiseringar drar ner.",
    "Kvalitet": "Lönsamhet, skuldsättning, vinstkvalitet och utdelningstillväxt. Bolag utan utdelning straffas inte.",
    "Värdering": "Trailing P/E, framåtblickande P/E och P/S – jämfört med aktiens egen historik och med sektorn. "
                 "Banker och fastighetsbolag värderas även på P/B. Högre betyg = mer attraktiv värdering.",
    "Risk": "Extrema kursrörelser, volatilitet, beta och korrelation mot index – på kort och lång sikt, lika vikt. "
            "Högre betyg = lägre risk.",
    "Fundamenta": "Samlat betyg av Vinst, Kvalitet, Värdering och Risk, där vinst och kvalitet väger tyngst. "
                  "Kombinera med Trend för styrka från båda perspektiven.",
}
FORSKNING = {
    "Trend": "Jegadeesh & Titman (1993), Moskowitz, Ooi & Pedersen (2012), Faber (2007)",
    "Vinst": "Bernard & Thomas (1989), Sloan (1996), Chan, Jegadeesh & Lakonishok (1996) om prognosändringar",
    "Kvalitet": "Novy-Marx (2013), Asness, Frazzini & Pedersen (2019), Piotroski (2000), Beneish (1999)",
    "Värdering": "Fama & French (1992), Campbell & Shiller (1998), Damodaran om sektormultiplar",
    "Risk": "Ang m.fl. (2006), Frazzini & Pedersen (2014), Baker, Bradley & Wurgler (2011)",
    "Fundamenta": "Asness, Moskowitz & Pedersen (2013) – värde och momentum kompletterar varandra",
}
# Ungefärliga typiska P/E per sektor (Damodaran, globala medianer, avrundade)
SEKTOR_PE = {"Technology": 25, "Healthcare": 22, "Consumer Defensive": 20, "Industrials": 19, "Consumer Cyclical": 17,
             "Communication Services": 18, "Basic Materials": 13, "Energy": 10, "Financial Services": 11,
             "Real Estate": 16, "Utilities": 16}
PB_SEKTORER = {"Financial Services", "Real Estate"}


def sk(x, gr, omvand=False):
    """1–5 med decimaler. gr = fyra stigande trösklar som motsvarar 1,5 / 2,5 / 3,5 / 4,5."""
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return None
    if omvand:
        x, gr = -x, [-g for g in reversed(gr)]
    xp = [gr[0] - (gr[1] - gr[0]), gr[0], gr[1], gr[2], gr[3], gr[3] + (gr[3] - gr[2])]
    return float(np.interp(x, xp, [1.0, 1.5, 2.5, 3.5, 4.5, 5.0]))


def _snitt(delar, min_antal=2):
    ok = [(b, w) for _, _, b, w in delar if b is not None]
    if len(ok) < min_antal:
        return None
    return round(sum(b * w for b, w in ok) / sum(w for _, w in ok), 1)


def _p(x, dec=0, sign=False):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "–"
    s = f"{x * 100:.{dec}f} %".replace(".", ",").replace("-", "−")
    return ("+" + s) if sign and x > 0 else s


def _x(x, dec=1):
    return "–" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{dec}f}".replace(".", ",").replace("-", "−")


def _kurs(d):
    h = d.get("hist")
    if h is None or h.empty:
        return pd.Series(dtype=float)
    c = h["Close"].copy()
    idx = pd.DatetimeIndex(c.index)
    c.index = (idx.tz_localize(None) if idx.tz is not None else idx).normalize()
    return c[~c.index.duplicated()].sort_index().dropna()


def borslista(g: dict) -> str:
    """Ungefärlig börslista utifrån börsvärdet (Large Cap ≥ 1 mdr EUR, Mid Cap ≥ 150 mn EUR)."""
    mcap = g.get("mcap")
    eur = {"SEK": 0.087, "NOK": 0.085, "DKK": 0.134, "USD": 0.92, "EUR": 1.0, "GBP": 1.17, "GBp": 0.0117,
           "CHF": 1.05}.get(g.get("valuta"))
    if not mcap or eur is None:
        return "–"
    m = mcap * eur
    return "Large Cap" if m >= 1e9 else "Mid Cap" if m >= 1.5e8 else "Small Cap"


def indexkod(ticker: str) -> str:
    t = ticker.upper()
    if t.endswith(".ST"):
        return "^OMX"
    if t.endswith(".CO"):
        return "^OMXC25"
    if t.endswith(".HE"):
        return "^OMXH25"
    if t.endswith(".OL") or t.endswith(".DE") or t.endswith(".PA") or t.endswith(".AS"):
        return "^STOXX50E"
    return "^GSPC"


# ---------- Faktorerna ----------

def trend(c: pd.Series):
    if len(c) < 260:
        return None, []
    p = float(c.iloc[-1])

    def avk(dagar, hoppa=0):
        if len(c) <= dagar:
            return None
        a, b = float(c.iloc[-1 - hoppa]), float(c.iloc[-1 - dagar])
        return a / b - 1 if b else None
    sma = {n: float(c.iloc[-n:].mean()) for n in (20, 50, 200)}
    sma200_forr = float(c.iloc[-221:-21].mean())
    lut = sma[200] / sma200_forr - 1
    delar = [
        ("Kurs mot SMA 200", _p(p / sma[200] - 1, 1, True), sk(p / sma[200] - 1, [-0.08, -0.02, 0.02, 0.08]), 0.20),
        ("SMA 200 lutning (1 mån)", _p(lut, 1, True), sk(lut, [-0.02, -0.005, 0.005, 0.02]), 0.15),
        ("Momentum 12 mån (exkl. senaste mån)", _p(avk(252, 21), 0, True), sk(avk(252, 21), [-0.2, -0.05, 0.05, 0.2]), 0.15),
        ("Kurs mot SMA 50", _p(p / sma[50] - 1, 1, True), sk(p / sma[50] - 1, [-0.06, -0.015, 0.015, 0.06]), 0.10),
        ("Utveckling 6 mån", _p(avk(126), 0, True), sk(avk(126), [-0.15, -0.04, 0.04, 0.15]), 0.10),
        ("Utveckling 3 mån", _p(avk(63), 0, True), sk(avk(63), [-0.1, -0.03, 0.03, 0.1]), 0.10),
        ("Kurs mot SMA 20", _p(p / sma[20] - 1, 1, True), sk(p / sma[20] - 1, [-0.04, -0.01, 0.01, 0.04]), 0.10),
        ("Utveckling 1 mån", _p(avk(21), 1, True), sk(avk(21), [-0.06, -0.02, 0.02, 0.06]), 0.10),
    ]
    return _snitt(delar, 4), delar


def vinst(d, r, s):
    fv = r.get("forvantningar", {})
    acc = None
    ta = s.get("_ta")
    if r.get("_g", {}).get("ni") is not None and r["_g"].get("cfo") is not None and ta:
        acc = (r["_g"]["ni"] - r["_g"]["cfo"]) / ta
    marg_andring = s.get("_ebit_m_andring")
    delar = [
        ("Vinsttillväxt per aktie (R12, år mot år)", _p(s.get("eps_g"), 0, True), sk(s.get("eps_g"), [-0.2, -0.05, 0.05, 0.2]), 0.25),
        ("Omsättningstillväxt (R12)", _p(s.get("rev_g"), 0, True), sk(s.get("rev_g"), [-0.1, 0.0, 0.05, 0.12]), 0.15),
        ("Prognosändring vinst, 3 mån", _p(fv.get("rev_3m"), 1, True), sk(fv.get("rev_3m"), [-0.1, -0.02, 0.02, 0.1]), 0.20),
        ("Senaste rapport mot förväntan", _p(fv.get("overrask"), 1, True), sk(fv.get("overrask"), [-0.1, -0.02, 0.02, 0.1]), 0.10),
        ("Kassaomvandling (kassaflöde / vinst)", _x(s.get("cfo_ni"), 2), sk(s.get("cfo_ni"), [0.5, 0.8, 1.0, 1.2]), 0.15),
        ("Periodiseringar (vinst − kassaflöde) / tillgångar", _p(acc, 1), sk(acc, [-0.05, 0.0, 0.05, 0.1], omvand=True), 0.10),
        ("Förändring rörelsemarginal, 1 år", _p(marg_andring, 1, True), sk(marg_andring, [-0.03, -0.01, 0.01, 0.03]), 0.05),
    ]
    return _snitt(delar, 3), delar


def kvalitet(d, r, s):
    pio = r.get("piotroski", {})
    pio_p = pio.get("poang") if pio.get("mojliga", 0) >= 6 else None
    ben = r.get("beneish", {}).get("m")
    dg5 = r.get("utdelning", {}).get("dg5")
    delar = [
        ("ROIC", _p(s.get("roic"), 1), sk(s.get("roic"), [0.03, 0.07, 0.12, 0.18]), 0.20),
        ("EBIT-marginal", _p(s.get("ebit_m"), 1), sk(s.get("ebit_m"), [0.03, 0.07, 0.12, 0.20]), 0.15),
        ("Bruttolönsamhet (bruttoresultat / tillgångar)", _p(r.get("lonsamhet", {}).get("bruttolons"), 0),
         sk(r.get("lonsamhet", {}).get("bruttolons"), [0.10, 0.20, 0.30, 0.45]), 0.15),
        ("Nettoskuld/EBITDA", _x(s.get("nd_ebitda")), sk(s.get("nd_ebitda"), [0.5, 1.5, 2.5, 4.0], omvand=True), 0.15),
        ("Soliditet", _p(s.get("soliditet"), 0), sk(s.get("soliditet"), [0.20, 0.30, 0.40, 0.55]), 0.10),
        ("Piotroski F-score", f"{pio_p} av {pio.get('mojliga')}" if pio_p is not None else "–", sk(pio_p, [2.5, 4.5, 5.5, 7.5]), 0.15),
        ("Beneish M-score (vinstkvalitet)", _x(ben, 2) + (" – varning" if ben is not None and ben > -1.78 else ""),
         (1.0 if ben > -1.78 else 4.5) if ben is not None else None, 0.05),
    ]
    if dg5 is not None:  # Bolag utan utdelning straffas inte
        delar.append(("Utdelningstillväxt, 5 år per år", _p(dg5, 1, True), sk(dg5, [-0.05, 0.0, 0.03, 0.08]), 0.05))
    return _snitt(delar, 3), delar


def vardering(d, g, r, s, sektor):
    val = r.get("vardering", {})
    delar = []
    try:
        a = V.analys(d, g, val)
    except Exception:
        a = {}
    if a.get("zon") is not None:
        delar.append((f"{a['val']['matt']} mot egen 5-årshistorik", f"{V.ZONER[a['zon']].lower()} ({_x(a.get('nu_multipel'))}× mot "
                      f"mittvärde {_x(a.get('median'))}×)", 5.0 - a["zon"], 0.30))
    pe, fpe = s.get("pe"), s.get("pe_fram")
    med = a.get("median") if (a.get("val") or {}).get("matt") == "P/E" else None
    if fpe and med and fpe > 0:
        delar.append(("Framåtblickande P/E mot egen historik", f"{_x(fpe)}× mot {_x(med)}×", sk(fpe / med, [0.8, 0.95, 1.15, 1.4], omvand=True), 0.20))
    typ = SEKTOR_PE.get(sektor)
    if typ and pe and pe > 0:
        delar.append((f"P/E mot sektorn (typiskt {typ}×)", f"{_x(pe)}×", sk(pe / typ, [0.7, 0.9, 1.2, 1.5], omvand=True), 0.20))
    elif typ and fpe and fpe > 0:
        delar.append((f"Framåt-P/E mot sektorn (typiskt {typ}×)", f"{_x(fpe)}×", sk(fpe / typ, [0.7, 0.9, 1.2, 1.5], omvand=True), 0.20))
    ps = s.get("ps")
    if ps:
        delar.append(("P/S", f"{_x(ps)}×", sk(ps, [0.8, 1.5, 3.0, 6.0], omvand=True), 0.10))
    if sektor in PB_SEKTORER and s.get("pb"):
        delar.append(("P/B (bank och fastighet)", f"{_x(s['pb'])}×", sk(s["pb"], [0.7, 1.0, 1.4, 2.0], omvand=True), 0.25))
    fy = val.get("fcf_yield")
    if fy is not None:
        delar.append(("Fritt kassaflöde / börsvärde", _p(fy, 1), sk(fy, [0.0, 0.03, 0.05, 0.08]), 0.10))
    return _snitt(delar, 2), delar


def risk(c: pd.Series, idx: pd.Series):
    if len(c) < 260:
        return None, []
    r = np.log(c / c.shift(1)).dropna()
    r1, r3 = r.iloc[-252:], r.iloc[-756:]

    def extrem(x):
        return float((abs(np.percentile(x, 1)) + np.percentile(x, 99)) / 2) if len(x) > 100 else None
    vol_3m, vol_3y = float(r.iloc[-63:].std() * math.sqrt(252)), float(r3.std() * math.sqrt(252))
    beta1 = beta3 = korr1 = korr3 = None
    if idx is not None and len(idx) > 260:
        ri = np.log(idx / idx.shift(1)).dropna()
        for n, namn in ((252, "1"), (756, "3")):
            df = pd.concat([r.iloc[-n:], ri], axis=1, join="inner").dropna()
            if len(df) > 100 and df.iloc[:, 1].var() > 0:
                b = float(df.cov().iloc[0, 1] / df.iloc[:, 1].var())
                k = float(df.corr().iloc[0, 1])
                if namn == "1":
                    beta1, korr1 = b, k
                else:
                    beta3, korr3 = b, k
    e1, e3 = extrem(r1), extrem(r3)
    delar = [
        ("Extrema dagsrörelser, 1 år (1 %-svansarna)", _p(e1, 1), sk(e1, [0.025, 0.035, 0.05, 0.07], omvand=True), 0.125),
        ("Extrema dagsrörelser, 3 år", _p(e3, 1), sk(e3, [0.025, 0.035, 0.05, 0.07], omvand=True), 0.125),
        ("Volatilitet, 3 mån (per år)", _p(vol_3m, 0), sk(vol_3m, [0.2, 0.28, 0.38, 0.5], omvand=True), 0.125),
        ("Volatilitet, 3 år (per år)", _p(vol_3y, 0), sk(vol_3y, [0.2, 0.28, 0.38, 0.5], omvand=True), 0.125),
        ("Beta mot index, 1 år", _x(beta1, 2), sk(abs(beta1) if beta1 is not None else None, [0.75, 1.0, 1.3, 1.6], omvand=True), 0.125),
        ("Beta mot index, 3 år", _x(beta3, 2), sk(abs(beta3) if beta3 is not None else None, [0.75, 1.0, 1.3, 1.6], omvand=True), 0.125),
        ("Korrelation mot index, 1 år (förutsägbarhet)", _x(korr1, 2), sk(korr1, [0.2, 0.35, 0.5, 0.65]), 0.125),
        ("Korrelation mot index, 3 år", _x(korr3, 2), sk(korr3, [0.2, 0.35, 0.5, 0.65]), 0.125),
    ]
    return _snitt(delar, 3), delar


def alla(d: dict, g: dict, r: dict, s: dict, index_kurs: pd.Series | None = None) -> dict:
    """Alla faktorbetyg. s = nyckeltal.senaste(d) kompletterat med några hjälptal."""
    r = dict(r)
    r["_g"] = g
    c = _kurs(d)
    idx = None
    if index_kurs is not None and len(index_kurs):
        idx = index_kurs.copy()
        ii = pd.DatetimeIndex(idx.index)
        idx.index = (ii.tz_localize(None) if ii.tz is not None else ii).normalize()
        idx = idx[~idx.index.duplicated()].sort_index()
    sektor = (d.get("info") or {}).get("sector", "")
    ut = {}
    for namn, (varde, delar) in {
        "Trend": trend(c), "Vinst": vinst(d, r, s), "Kvalitet": kvalitet(d, r, s),
        "Värdering": vardering(d, g, r, s, sektor), "Risk": risk(c, idx),
    }.items():
        ut[namn] = {"varde": varde, "delar": delar}
    vikter = {"Vinst": 0.3, "Kvalitet": 0.3, "Värdering": 0.2, "Risk": 0.2}
    ok = [(ut[k]["varde"], w) for k, w in vikter.items() if ut[k]["varde"] is not None]
    fund = round(sum(v * w for v, w in ok) / sum(w for _, w in ok), 1) if len(ok) >= 3 else None
    ut["Fundamenta"] = {"varde": fund, "delar": [(k, _x(ut[k]["varde"]), ut[k]["varde"], w) for k, w in vikter.items()]}
    return ut


def stjarnor(x) -> str:
    """Stjärnor avrundade till hela, t.ex. ★★★★☆ för 3,7."""
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "–"
    n = int(min(5, max(0, round(x))))
    return "★" * n + "☆" * (5 - n)


def hjalptal(d: dict, s: dict) -> dict:
    """Kompletterar nyckeltalen med det betygen behöver utöver senaste värdena."""
    import nyckeltal as N
    s = dict(s)
    try:
        y = N.berakna(d, "Y", ar=4)
        m = y["ebit_m"].dropna()
        s["_ebit_m_andring"] = float(m.iloc[-1] - m.iloc[-2]) if len(m) >= 2 else None
    except Exception:
        s["_ebit_m_andring"] = None
    import fundamenta as F
    s["_ta"] = F.bal(d, "ta")
    return s
