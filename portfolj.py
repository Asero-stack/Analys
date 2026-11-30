"""Beräkningar för portföljen: värde, fördelning, risk, utdelning och tips.

Rena funktioner utan nätverk. Indata:
- innehav: lista med {"ticker", "antal", "gav"} (gav = anskaffningskurs per aktie i aktiens valuta, valfri)
- info: {ticker: data.hamta_innehav(ticker)}
- fx: {valuta: växelkursserie mot basvalutan}
"""
import math

import numpy as np
import pandas as pd

MANADER = ["jan", "feb", "mar", "apr", "maj", "jun", "jul", "aug", "sep", "okt", "nov", "dec"]
RISKNIVAER = ["Mycket låg", "Låg", "Måttlig", "Hög", "Mycket hög"]


def _naiv(s):
    s = s.copy()
    idx = pd.DatetimeIndex(s.index)
    s.index = (idx.tz_localize(None) if idx.tz is not None else idx).normalize()
    return s[~s.index.duplicated(keep="last")]


def normalisera_valuta(valuta, pris_serie_eller_tal):
    """Pence (GBp) → pund. Returnerar (valuta, faktor)."""
    if valuta in ("GBp", "GBX"):
        return "GBP", 0.01
    if valuta == "ILA":
        return "ILS", 0.01
    if valuta == "ZAc":
        return "ZAR", 0.01
    return valuta, 1.0


def fx_nu(fx, valuta):
    s = fx.get(valuta)
    if s is None:
        return 1.0
    return float(s.iloc[-1]) if len(s) else None


def tabell(innehav, info, fx, bas):
    rader = []
    for h in innehav:
        d = info.get(h["ticker"])
        if not d or not d["pris"]:
            rader.append({"Ticker": h["ticker"], "Namn": "Hittades inte", "fel": True})
            continue
        val, faktor = normalisera_valuta(d["valuta"], None)
        kurs_fx = 1.0 if val == bas else fx_nu(fx, val)
        if kurs_fx is None:
            rader.append({"Ticker": h["ticker"], "Namn": d["namn"], "fel": True})
            continue
        pris = d["pris"] * faktor
        varde = h["antal"] * pris * kurs_fx
        utd_ps = utdelning_12m(d) * faktor
        gav = h.get("gav")
        ansk = h["antal"] * gav * faktor * kurs_fx if gav else None
        rader.append({
            "Ticker": d.get("upplost") or h["ticker"], "Namn": d["namn"], "Antal": h["antal"], "Kurs": pris, "Valuta": val,
            "Värde": varde, "Sektor": d["sektor"], "Land": d["land"], "Beta": d["beta"],
            "Utdelning/aktie": utd_ps, "Utdelning/år": h["antal"] * utd_ps * kurs_fx,
            "Direktavkastning": utd_ps / pris if pris else None,
            "Anskaffning": ansk, "Vinst": (varde - ansk) if ansk else None,
            "Vinst %": (varde / ansk - 1) if ansk else None, "fel": False,
        })
    df = pd.DataFrame(rader)
    if df.empty or "Värde" not in df:
        return df
    ok = ~df["fel"]
    total = df.loc[ok, "Värde"].sum()
    df["Vikt"] = df["Värde"] / total if total else None
    return df.sort_values("Värde", ascending=False, na_position="last").reset_index(drop=True)


def utdelning_12m(d):
    s = d["utdelningar"]
    if isinstance(s, pd.Series) and len(s):
        s = _naiv(s)
        sista = s[s.index > pd.Timestamp.now().normalize() - pd.Timedelta(days=365)]
        if len(sista):
            return float(sista.sum())
    return float(d.get("utdelning_info") or 0.0)


def utdelning_per_manad(innehav, info, fx, bas):
    """Utdelning per månad, utifrån när aktierna gick ex-utdelning de senaste 12 månaderna."""
    manad = np.zeros(12)
    per_aktie = {}
    for h in innehav:
        d = info.get(h["ticker"])
        if not d or not isinstance(d["utdelningar"], pd.Series) or not len(d["utdelningar"]):
            continue
        val, faktor = normalisera_valuta(d["valuta"], None)
        kurs_fx = 1.0 if val == bas else fx_nu(fx, val)
        if not kurs_fx:
            continue
        s = _naiv(d["utdelningar"])
        s = s[s.index > pd.Timestamp.now().normalize() - pd.Timedelta(days=365)]
        rad = np.zeros(12)
        for dt_, belopp in s.items():
            rad[dt_.month - 1] += belopp * faktor * h["antal"] * kurs_fx
        manad += rad
        per_aktie[h["ticker"]] = rad
    return manad, per_aktie


def daglig_serie(innehav, info, fx, bas):
    """Portföljens värde per dag senaste året i basvaluta, plus varje innehavs värdeserie."""
    serier = {}
    for h in innehav:
        d = info.get(h["ticker"])
        if not d or not len(d["kurs"]):
            continue
        val, faktor = normalisera_valuta(d["valuta"], None)
        k = _naiv(d["kurs"]) * faktor
        if val != bas:
            f = fx.get(val)
            if f is None or not len(f):
                continue
            k = k * _naiv(f).reindex(k.index, method="ffill")
        serier[h["ticker"]] = k * h["antal"]
    if not serier:
        return pd.Series(dtype=float), pd.DataFrame()
    df = pd.DataFrame(serier).sort_index().ffill().dropna()
    return df.sum(axis=1), df


def risk(df_tab, total_serie, delserier):
    ut = {"vol": None, "drawdown": None, "beta": None, "korr_par": [], "n": 0}
    ok = df_tab[~df_tab["fel"]] if "fel" in df_tab else df_tab
    ut["n"] = len(ok)
    if len(total_serie) > 30:
        r = np.log(total_serie / total_serie.shift(1)).dropna()
        ut["vol"] = float(r.std() * math.sqrt(252))
        ut["drawdown"] = float((total_serie / total_serie.cummax() - 1).min())
    b = ok.dropna(subset=["Beta"])
    if len(b):
        ut["beta"] = float((b["Beta"] * b["Vikt"]).sum() / b["Vikt"].sum())
    if delserier.shape[1] >= 2:
        avk = np.log(delserier / delserier.shift(1)).dropna()
        c = avk.corr()
        kol = list(c.columns)
        for i in range(len(kol)):
            for j in range(i + 1, len(kol)):
                if c.iloc[i, j] >= 0.8:
                    ut["korr_par"].append((kol[i], kol[j], float(c.iloc[i, j])))
    vikter = ok["Vikt"].fillna(0).values
    ut["hhi"] = float((vikter ** 2).sum()) if len(vikter) else None
    ut["effektivt_antal"] = 1 / ut["hhi"] if ut["hhi"] else None
    ut["storsta"] = (ok.iloc[0]["Ticker"], float(ok.iloc[0]["Vikt"])) if len(ok) else None
    sektor = ok.groupby("Sektor")["Vikt"].sum().sort_values(ascending=False)
    ut["storsta_sektor"] = (sektor.index[0], float(sektor.iloc[0])) if len(sektor) else None
    valuta = ok.groupby("Valuta")["Vikt"].sum().sort_values(ascending=False)
    ut["storsta_valuta"] = (valuta.index[0], float(valuta.iloc[0])) if len(valuta) else None

    # Betyg 1–5 (5 = mycket hög risk): volatilitet som grund, koncentration drar upp
    v = ut["vol"]
    niva = 3 if v is None else 1 if v < 0.10 else 2 if v < 0.15 else 3 if v < 0.22 else 4 if v < 0.30 else 5
    skal = []
    if ut["storsta"] and ut["storsta"][1] > 0.25:
        niva += 1; skal.append(f"ett enskilt innehav är {round(ut['storsta'][1] * 100)} % av portföljen")
    elif ut["storsta_sektor"] and ut["storsta_sektor"][1] > 0.50:
        niva += 1; skal.append(f"{round(ut['storsta_sektor'][1] * 100)} % ligger i en sektor")
    elif ut["n"] < 5:
        niva += 1; skal.append("portföljen har färre än 5 innehav")
    ut["niva"] = max(1, min(5, niva))
    ut["skal"] = skal
    return ut


def _p(x, dec=0):
    return f"{x * 100:.{dec}f} %".replace(".", ",").replace("-", "−")


def tips(df_tab, rk, utd_ar, total, bas):
    t = []
    ok = df_tab[~df_tab["fel"]]
    if rk["storsta"] and rk["storsta"][1] > 0.20:
        t.append(("Koncentration", f"{rk['storsta'][0]} är {_p(rk['storsta'][1])} av portföljen. Många sätter en gräns på "
                  "10–20 % per aktie, så att ett enskilt bolag inte kan sänka hela portföljen."))
    if rk["effektivt_antal"] and rk["effektivt_antal"] < 10:
        t.append(("Spridning", f"Portföljen motsvarar ungefär {rk['effektivt_antal']:.0f} lika stora innehav. Studier visar att "
                  "det mesta av den bolagsspecifika risken försvinner först runt 20–30 aktier (Statman 1987), och att "
                  "privatpersoner ofta har för få (Goetzmann & Kumar 2008)."))
    if rk["storsta_sektor"] and rk["storsta_sektor"][1] > 0.40:
        t.append(("Sektor", f"{_p(rk['storsta_sektor'][1])} ligger i {rk['storsta_sektor'][0]}. Aktier i samma sektor rör sig "
                  "ofta tillsammans, så risken är större än antalet innehav antyder."))
    if rk["storsta_valuta"] and rk["storsta_valuta"][1] > 0.80 and len(ok) >= 3:
        t.append(("Valuta", f"{_p(rk['storsta_valuta'][1])} är i {rk['storsta_valuta'][0]}. "
                  + ("Allt i hemmavalutan ger hemmamarknadsbias – svenska investerare har historiskt för lite utlandsexponering "
                     "(French & Poterba 1991)." if rk["storsta_valuta"][0] == bas else
                     f"Växelkursen mot {bas} påverkar då avkastningen mycket.")))
    for a, b, c in rk["korr_par"][:3]:
        t.append(("Samvariation", f"{a} och {b} har rört sig nästan likadant senaste året (korrelation {str(round(c, 2)).replace('.', ',')}). "
                  "De ger mindre riskspridning än det ser ut."))
    if rk["beta"] is not None and rk["beta"] > 1.2:
        t.append(("Marknadskänslighet", f"Viktat beta {str(round(rk['beta'], 2)).replace('.', ',')}: portföljen svänger mer än marknaden. "
                  "Fundera på om det passar din risknivå."))
    if total and utd_ar / total < 0.01 and len(ok):
        t.append(("Utdelning", "Portföljen ger under 1 % i utdelning per år. Det är inget problem om bolagen återinvesterar "
                  "eller köper tillbaka aktier – se total aktieägaravkastning i fundamentalanalysen."))
    forlust = ok[(ok["Vinst %"].notna()) & (ok["Vinst %"] < -0.25)] if "Vinst %" in ok else ok.iloc[0:0]
    for _, r in forlust.iterrows():
        t.append(("Förlust", f"{r['Ticker']} ligger {_p(r['Vinst %'])} back. Pröva aktien mot checklistan igen: skulle du köpa "
                  "den idag? Man håller gärna kvar förlorare för länge (Odean 1998)."))
    if not t:
        t.append(("Bra spridning", "Inga tydliga varningsflaggor. Fortsätt följa portföljen och ombalansera om något "
                  "innehav växer sig för stort."))
    t.append(("Rutin", "Ombalansera på fasta tider, t.ex. en gång per kvartal eller när ett innehav avviker mer än 5 "
              "procentenheter från din målvikt – och skriv ner varför i journalen."))
    return t


def koda(innehav):
    """Kodar innehaven till en kort text för webbadressen, t.ex. AAPL:10:180;VOLV-B.ST:100."""
    delar = []
    for h in innehav:
        s = f"{h['ticker']}:{h['antal']:g}"
        if h.get("gav"):
            s += f":{h['gav']:g}"
        delar.append(s)
    return ";".join(delar)


def avkoda(text):
    ut = []
    for del_ in (text or "").split(";"):
        p = del_.split(":")
        if len(p) >= 2 and p[0].strip():
            try:
                ut.append({"ticker": p[0].strip().upper(), "antal": float(p[1]),
                           "gav": float(p[2]) if len(p) > 2 and p[2] else None})
            except ValueError:
                continue
    return ut
