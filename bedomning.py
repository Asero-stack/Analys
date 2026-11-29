"""Beräkningar för bedömningen i åtta steg:
Bolaget · Fas · Vallgrav · Tillväxt · Ledning · Risk · Värdering · Omdöme.

Alla betyg är på skalan 1–5 och bygger på öppna tumregler från nyckeltal.
Det som kräver mänsklig bedömning (vallgravens källor) fyller användaren i själv.
"""
import numpy as np
import pandas as pd

import fundamenta as F
import vardering as V


def _n(x, dec=1):
    """Svenskt talformat med riktigt minustecken."""
    return f"{x:.{dec}f}".replace(".", ",").replace("-", "−")


def _p(x, dec=0):
    return _n(x * 100, dec) + " %"


def _clamp(x, lo=1, hi=5):
    return int(max(lo, min(hi, round(x))))


def skala(x, gr):
    """1–5 efter fyra stigande trösklar."""
    if x is None:
        return None
    return 1 + sum(x >= t for t in gr)


def arsserie(df, keys):
    """[(år, värde)] från äldst till nyast."""
    ut = []
    for i, c in enumerate(F._cols(df)):
        x = F.v(df, keys, i)
        if x is not None:
            ut.append((pd.Timestamp(c).year, x))
    return list(reversed(ut))


# ---------- 1. Bolaget ----------

def bolaget(d, g, r):
    info = d["info"]
    chef = None
    for o in info.get("companyOfficers", []) or []:
        titel = (o.get("title") or "").lower()
        if "chief executive" in titel or "ceo" in titel:
            chef = {"namn": o.get("name"), "titel": o.get("title")}
            break
    l, t, s, val = r["lonsamhet"], r["tillvaxt"], r["skulder"], r["vardering"]
    return {
        "beskrivning": info.get("longBusinessSummary"),
        "sektor": info.get("sector"), "bransch": info.get("industry"), "land": info.get("country"),
        "anstallda": info.get("fullTimeEmployees"), "hemsida": info.get("website"), "chef": chef,
        "oversikt": {
            "Lönsamhet (12 mån)": [("Bruttomarginal", l["brutto"], "%"), ("Rörelsemarginal", l["rorelse"], "%"),
                                   ("Nettomarginal", l["netto"], "%"), ("FCF-marginal", r["kassaflode"]["fcf_marg"], "%")],
            "Finansiell styrka": [("Kassa och placeringar", g["cash"], "belopp"), ("Total skuld", g["debt"], "belopp"),
                                  ("Skuld / eget kapital", s["de"], "x"), ("Räntetäckning (EBIT/ränta)", s["rantetackning"], "x")],
            "Tillväxt per år": [("Omsättning 1 år", t["rev"]["1"], "%+"), ("Omsättning 3 år", t["rev"]["3"], "%+"),
                                ("Vinst per aktie 1 år", t["eps"]["1"], "%+"), ("Vinst per aktie 3 år", t["eps"]["3"], "%+")],
            "Värdering": [("P/S", val["ps"], "x"), ("P/E", val["pe"], "x"), ("P/E framåt", val["pe_fram"], "x"),
                          ("P/FCF", F.div(g["mcap"], g["fcf"]) if (g["fcf"] or 0) > 0 else None, "x")],
        },
    }


# ---------- 2. Fas (fem faser) ----------

FASER = ["Uppstart", "Hypertillväxt", "Rörelsehävstång", "Kapitalåterföring", "Nedgång"]
FAS_TEXT = [
    "Förlust och liten försäljning – bolaget bygger fortfarande sin affär.",
    "Försäljningen växer snabbt men vinsten är liten eller negativ.",
    "Växer och är lönsamt, men återinvesterar i stället för att dela ut pengar.",
    "Lönsamt och delar ut en stor del av vinsten via utdelning och återköp.",
    "Försäljningen och lönsamheten krymper.",
]


def fas5(d, g, r):
    ia = d["ia"]
    rev = arsserie(ia, F.K["rev"])
    ebit = arsserie(ia, F.K["ebit"])
    aktier = arsserie(ia, F.K["dshares"])
    if g["rev"]:
        rev = rev + [("12 mån", g["rev"])]
    if g["ebit"] is not None:
        ebit = ebit + [("12 mån", g["ebit"])]

    n = len(rev) - 1
    rev_cagr = F.cagr(rev[-1][1], rev[0][1], max(n - 1, 1)) if n >= 1 else None  # sista punkten är 12 mån
    ebit_nu = g["ebit"]
    marg = F.div(ebit_nu, g["rev"])
    ebit_trend = (ebit[-1][1] - ebit[0][1]) if len(ebit) >= 2 else None
    utbet = abs(g["divpaid"] or 0) + abs(g["buyback"] or 0)
    andel = F.div(utbet, g["ni"]) if (g["ni"] or 0) > 0 else None
    aktie_g = F.chg(aktier[-1][1], aktier[0][1]) if len(aktier) >= 2 else None

    if rev_cagr is not None and rev_cagr < 0 and ebit_trend is not None and ebit_trend < 0:
        fas = 5
    elif ebit_nu is None or ebit_nu <= 0:
        fas = 2 if (rev_cagr or 0) >= 0.20 else 1
    elif (marg or 0) < 0.05 and (rev_cagr or 0) >= 0.20:
        fas = 2
    elif (andel or 0) >= 0.5 or (aktie_g is not None and aktie_g < -0.02):
        fas = 4
    else:
        fas = 3

    return {
        "fas": fas, "namn": FASER[fas - 1], "text": FAS_TEXT[fas - 1],
        "rev": rev, "ebit": ebit, "aktier": aktier, "rev_cagr": rev_cagr, "marg": marg,
        "utbet": utbet, "andel": andel, "aktie_g": aktie_g,
        "utdelning": abs(g["divpaid"] or 0), "aterkop": abs(g["buyback"] or 0),
        "vaxer": rev_cagr is not None and rev_cagr > 0.02,
        "lonsamt": ebit_nu is not None and ebit_nu > 0,
        "aterfor": (andel or 0) >= 0.25,
    }


# ---------- 3. Vallgrav ----------

BREDD = ["Ingen", "Tunn", "Smal", "Bred", "Mycket bred"]
RIKTNING = ["Krymper snabbt", "Krymper", "Stabil", "Växer", "Växer snabbt"]
KALLOR = [
    ("Byteskostnader", "Är det krångligt eller dyrt för kunderna att byta till en konkurrent?"),
    ("Nätverkseffekter", "Blir produkten mer värd ju fler som använder den?"),
    ("Immateriella tillgångar", "Varumärke, patent eller licenser som andra inte kan kopiera?"),
    ("Kostnadsfördelar", "Kan bolaget producera billigare än konkurrenterna, t.ex. genom skala?"),
    ("Motpositionering", "Har bolaget en affärsmodell som etablerade konkurrenter inte kan kopiera utan att skada sig själva?"),
]
KALLA_NIVAER = ["Ej bedömd", "Ingen", "Svag", "Måttlig", "Stark"]


def _roic_ar(d):
    ia, ba = d["ia"], d["ba"]
    ut = []
    for i in range(len(F._cols(ia))):
        ebit = F.v(ia, F.K["ebit"], i)
        eq, debt = F.v(ba, F.K["eq"], i), F.v(ba, F.K["debt"], i) or 0
        cash = (F.v(ba, F.K["cash"], i) or 0) + (F.v(ba, F.K["lt_inv"], i) or 0)
        ic = (eq or 0) + debt - cash
        if ebit is not None and ic > 0:
            ut.append(ebit * 0.79 / ic)
    return list(reversed(ut))


def vallgrav(d, g, r):
    ia = d["ia"]
    rev = dict(arsserie(ia, F.K["rev"]))
    gp = dict(arsserie(ia, F.K["gp"]))
    ebit = dict(arsserie(ia, F.K["ebit"]))
    ar = sorted(set(rev) & set(ebit))
    op = [ebit[a] / rev[a] for a in ar if rev[a]]
    bm = [gp[a] / rev[a] for a in ar if a in gp and rev[a]]
    roic = _roic_ar(d)

    tecken = []
    p = 0
    if bm and np.mean(bm) >= 0.40:
        p += 1; tecken.append("Hög bruttomarginal (≥ 40 %) – kunderna betalar för något de inte enkelt får billigare.")
    if op and np.mean(op) >= 0.15:
        p += 1; tecken.append("Hög rörelsemarginal (≥ 15 %) över flera år.")
    if roic and np.mean(roic) >= 0.15:
        p += 1; tecken.append("Hög avkastning på investerat kapital (≥ 15 %) – konkurrensen har inte pressat ner den.")
    if len(op) >= 3 and np.std(op) < 0.03:
        p += 1; tecken.append("Stabila marginaler år efter år.")
    bredd = 1 + p

    lutning = (op[-1] - op[0]) / (len(op) - 1) if len(op) >= 2 else None
    if lutning is None:
        riktning = None
    else:
        riktning = 5 if lutning > 0.01 else 4 if lutning > 0.003 else 3 if lutning > -0.003 else 2 if lutning > -0.01 else 1
    return {"bredd": bredd, "riktning": riktning, "tecken": tecken, "op": op, "bm": bm, "roic": roic, "ar": ar}


def vallgrav_med_egen(vg, egna):
    """Väger ihop nyckeltalens bredd med användarens bedömning av källorna (om ifylld)."""
    satta = [KALLA_NIVAER.index(x) - 1 for x in egna if x and x != "Ej bedömd"]  # 0–3
    if not satta:
        return vg["bredd"], None
    egen = 1 + 4 * (max(satta) * 0.6 + np.mean(satta) * 0.4) / 3  # 1–5, starkaste källan väger mest
    return _clamp((vg["bredd"] + egen) / 2), egen


# ---------- 4. Tillväxt ----------

TILLVAXT_NIVAER = ["Låg", "Under snittet", "Genomsnittlig", "Över snittet", "Hög"]


def tillvaxt5(d, g, r):
    t = r["tillvaxt"]
    eps = V.eps_rullande(d)
    eps_cagr = {}
    if not eps.empty:
        sist = eps.index.max()
        for ar in (1, 3, 5):
            tidig = eps[eps.index <= sist - pd.DateOffset(years=ar) + pd.Timedelta(days=45)]
            if not tidig.empty:
                eps_cagr[ar] = F.cagr(float(eps.iloc[-1]), float(tidig.iloc[-1]), ar)
    rev = arsserie(d["ia"], F.K["rev"])
    arlig = [(rev[i][0], F.chg(rev[i][1], rev[i - 1][1])) for i in range(1, len(rev))]
    bas = t["rev"]["3"] if t["rev"]["3"] is not None else t["rev"]["lang"]
    return {
        "betyg": skala(bas, [0.0, 0.05, 0.10, 0.15]),
        "rev": {1: t["rev"]["1"], 3: t["rev"]["3"], "lang": t["rev"]["lang"], "max_ar": t["rev"]["max_ar"]},
        "eps": {1: eps_cagr.get(1, t["eps"]["1"]), 3: eps_cagr.get(3, t["eps"]["3"]), 5: eps_cagr.get(5)},
        "arlig": arlig, "eps_serie": eps,
    }


# ---------- 5. Ledning ----------

LEDNING_NIVAER = ["Svag", "Under snittet", "Godkänd", "Bra", "Mycket bra"]


def ledning(d, g, r):
    ed = d["rapportdatum"]
    kvartal = []
    if not ed.empty and {"EPS Estimate", "Reported EPS"} <= set(ed.columns):
        x = ed.dropna(subset=["EPS Estimate", "Reported EPS"]).sort_index().iloc[-8:]
        for dt_, row in x.iterrows():
            ts = pd.Timestamp(dt_)
            kvartal.append({"datum": ts, "etikett": f"{ts:%b %Y}", "prognos": float(row["EPS Estimate"]),
                            "utfall": float(row["Reported EPS"]),
                            "slog": float(row["Reported EPS"]) >= float(row["EPS Estimate"])})
    slog = sum(k["slog"] for k in kvartal)
    overrask = [F.chg(k["utfall"], k["prognos"]) for k in kvartal if k["prognos"]]
    snitt = float(np.mean(overrask)) if overrask else None

    p = 1.0
    if kvartal:
        p += 1.0 if slog / len(kvartal) >= 0.75 else 0.5 if slog / len(kvartal) >= 0.5 else 0
    roic = r["lonsamhet"]["roic"]
    if roic is not None and roic >= 0.15:
        p += 1
    if r["kapital"]["aktier_g"] is not None and r["kapital"]["aktier_g"] <= 0:
        p += 1
    agande = r["insiders"]["insider_agande"]
    if agande is not None and agande >= 0.01:
        p += 1
    return {"betyg": _clamp(p), "kvartal": kvartal, "slog": slog, "snitt": snitt,
            "agande": agande, "roic": roic, "aktier_g": r["kapital"]["aktier_g"]}


# ---------- 6. Risk ----------

RISK_NIVAER = ["Mycket hög", "Hög", "Måttlig", "Låg", "Mycket låg"]


def risk5(d, g, r):
    s, k, rk = r["skulder"], r["kassaflode"], r["risk"]
    z, m = r["altman"].get("z"), r["beneish"].get("m")

    def fin():
        nd, rt = s["nd_ebitda"], s["rantetackning"]
        if nd is None:
            return 1, "Skuldmåtten saknas."
        niva = 2 if (nd < 1 and (rt is None or rt > 8)) else 1 if nd < 3 else 0
        if (g["fcf"] or 0) < 0:
            niva = max(0, niva - 1)
        txt = f"Nettoskuld/EBITDA {_n(nd)}" + (" (nettokassa)" if nd < 0 else "")
        txt += f", räntetäckning {_n(rt, 0)}×" if rt else ""
        txt += ", men fritt kassaflöde är negativt" if (g["fcf"] or 0) < 0 else ""
        return niva, txt + "."

    def kurs():
        vol, beta = rk["vol"], rk["beta"]
        if vol is None:
            return 1, "Kurshistorik saknas."
        niva = 2 if (vol < 0.25 and (beta or 1) < 1.1) else 1 if vol < 0.40 else 0
        txt = f"Volatilitet {_p(vol)} per år" + (f", beta {_n(beta, 2)}" if beta else "")
        if rk["drawdown"] is not None:
            txt += f", största nedgång senaste året {_p(rk['drawdown'])}"
        return niva, txt + "."

    def redov():
        cfo_ni = k["cfo_ni"]
        if m is None:
            return 1, "Underlag för Beneish M-score saknas."
        niva = 2 if (m < -2.22 and (cfo_ni or 0) > 0.9) else 1 if m < -1.78 else 0
        return niva, f"Beneish M-score {_n(m, 2)} (varning över −1,78)" + \
            (f", kassaflöde/vinst {_n(cfo_ni, 2)}" if cfo_ni else "") + "."

    def konkurs():
        if z is None:
            return 1, "Underlag för Altman Z saknas."
        niva = 2 if z > 2.99 else 1 if z > 1.81 else 0
        return niva, f"Altman Z-score {_n(z)} (säker zon över 2,99)."

    fragor = [("Hur stark är ekonomin?", ["Svag", "Blandad", "Stark"], *fin()),
              ("Hur mycket svänger aktien?", ["Mycket", "Måttligt", "Lite"], *kurs()),
              ("Går att lita på redovisningen?", ["Varning", "Oklart", "Ja"], *redov()),
              ("Finns konkursrisk?", ["Ja", "Viss", "Nej"], *konkurs())]
    poang = sum(f[2] - 1 for f in fragor)  # −4 … +4
    return {"betyg": _clamp(3 + poang / 2), "fragor": fragor}


# ---------- 8. Omdöme ----------

BESLUT = ["Sälj", "Avstå", "Behåll", "Bevaka", "Köp"]
SAMMANFATTNING = {5: "Mycket bra", 4: "Bra", 3: "Godkänd", 2: "Svag", 1: "Dålig"}


def lonsamhet_betyg(r):
    l = r["lonsamhet"]
    a = skala(l["rorelse"], [0.0, 0.08, 0.15, 0.25])
    b = skala(l["bruttolons"], [0.10, 0.20, 0.30, 0.45])
    vals = [x for x in (a, b) if x is not None]
    return _clamp(np.mean(vals)) if vals else None


def omdome(betyg, vard_zon):
    """betyg: dict med 1–5 för bolaget. vard_zon: 0 (mycket attraktiv) … 4 (mycket dyr)."""
    vals = [v for v in betyg.values() if v is not None]
    if not vals:
        return None
    komp = float(np.mean(vals))
    vardbetyg = None if vard_zon is None else 5 - vard_zon
    v = vardbetyg if vardbetyg is not None else 3
    if komp >= 3.5:
        beslut = 4 if v >= 4 else 3 if v == 3 else 2
    elif komp >= 2.5:
        beslut = 3 if v >= 4 else 2 if v == 3 else 1
    else:
        beslut = 1 if v >= 4 else 0
    bolag_txt = "Toppbolag" if komp >= 4.2 else "Bra bolag" if komp >= 3.5 else "Medelbra bolag" if komp >= 2.5 else "Svagt bolag"
    vard_txt = {5: "mycket attraktiv värdering", 4: "attraktiv värdering", 3: "rimlig värdering",
                2: "dyr värdering", 1: "mycket dyr värdering"}.get(vardbetyg, "värdering saknas")
    return {"komposit": komp, "vardbetyg": vardbetyg, "beslut": beslut,
            "rubrik": f"{bolag_txt}, {vard_txt}.", "niva": SAMMANFATTNING[_clamp(komp)]}
