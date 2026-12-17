"""Fair value – vad aktien kan vara värd, räknat på flera oberoende sätt.

Varje metod ger ett intervall (lågt, mitt, högt) per aktie. De fundamentala metodernas mittvärden
vägs ihop med medianen, och analytikernas riktkurs vägs in med 25 % (riktkurser brukar ligga för högt
och följa efter kursen – Brav & Lehavy 2003, Bradshaw, Brown & Huang 2013).
"""
import numpy as np

import betyg as BT
import fundamenta as F
import vardering as V

OMDOMEN = ["Sälj", "Avstå", "Behåll", "Bevaka", "Köp"]


def _prognos(df, rad):
    if df is None or df.empty or rad not in df.index or "avg" not in df.columns:
        return None
    x = df.loc[rad, "avg"]
    return float(x) if x == x else None


def _ok(*xs):
    return all(x is not None and x == x and x > 0 for x in xs)


def metoder(d: dict, g: dict, r: dict, wacc: float, tg: float) -> list:
    ut = []
    pris, aktier = g["pris"], g["aktier"]
    eps_ttm = g.get("eps_ttm")
    eps_fram = _prognos(d.get("eps_prognos"), "+1y") or _prognos(d.get("eps_prognos"), "0y")
    eps_bas = eps_fram if _ok(eps_fram) else eps_ttm
    bas_txt = "nästa års vinstprognos" if _ok(eps_fram) else "vinsten senaste 12 mån"

    # 1. Kassaflödesvärdering
    bd = r.get("billig_dyr", {})
    if bd.get("dcf"):
        v = sorted(x for _, x in bd["dcf"])
        if v[-1] > 0:
            ut.append({"namn": "Kassaflödesvärdering (DCF)", "lag": max(v[0], 0), "mitt": v[len(v) // 2], "hog": v[-1],
                       "text": f"Fritt kassaflöde växer {', '.join(f'{x:.0%}' for x, _ in bd['dcf'])} per år i 10 år, "
                               f"avkastningskrav {wacc:.1%}, evig tillväxt {tg:.1%}. Ändra i sidopanelen."})

    # 2. Bolagets egen historiska värdering
    try:
        a = V.analys(d, g, r["vardering"])
    except Exception:
        a = {}
    if a.get("gr") and a.get("val"):
        m = a["val"]["matt"]
        if m == "P/E" and _ok(eps_bas):
            gr = a["gr"]
            ut.append({"namn": "Egen historisk P/E", "lag": gr[1] * eps_bas, "mitt": a["median"] * eps_bas, "hog": gr[2] * eps_bas,
                       "text": f"Aktiens P/E de senaste 5 åren (mitten {a['median']:.1f}×, normalintervall {gr[1]:.1f}–{gr[2]:.1f}×) "
                               f"gånger {bas_txt} ({eps_bas:.2f})."})
        elif m == "P/S":
            b = a["val"]["bas"]
            rev_f = _prognos(d.get("oms_prognos"), "+1y")
            if _ok(rev_f, aktier):
                b = rev_f / aktier
            gr = a["gr"]
            ut.append({"namn": "Egen historisk P/S", "lag": gr[1] * b, "mitt": a["median"] * b, "hog": gr[2] * b,
                       "text": f"Aktiens P/S de senaste 5 åren (mitten {a['median']:.1f}×) gånger försäljning per aktie ({b:.2f})."})

    # 3. Sektorns typiska P/E
    sektor = (d.get("info") or {}).get("sector", "")
    typ = BT.SEKTOR_PE.get(sektor)
    if typ and _ok(eps_bas):
        ut.append({"namn": "Sektorns typiska P/E", "lag": typ * 0.8 * eps_bas, "mitt": typ * eps_bas, "hog": typ * 1.2 * eps_bas,
                   "text": f"Typiskt P/E för sektorn {sektor} är ungefär {typ}× (±20 %), gånger {bas_txt}. "
                           "Ungefärliga globala medianer – en grov jämförelse."})

    # 4. Normal EV/EBIT
    if _ok(g.get("ebit"), aktier):
        v = [(m * g["ebit"] - (g.get("netdebt") or 0)) / aktier for m in (10, 12, 14)]
        if v[1] > 0:
            ut.append({"namn": "Normal EV/EBIT (10–14×)", "lag": max(v[0], 0), "mitt": v[1], "hog": v[2],
                       "text": "Rörelseresultatet (12 mån) gånger 10–14, minus nettoskulden, per aktie. 12× motsvarar en "
                               "vinstavkastning på drygt 8 % – ungefär vad marknaden historiskt krävt (Greenblatt 2005)."})

    # 5. Grahams formel
    eq = F.bal(d, "eq")
    if _ok(eps_ttm, eq, aktier):
        bvps = eq / aktier
        gn = (22.5 * eps_ttm * bvps) ** 0.5
        ut.append({"namn": "Grahams tal", "lag": gn * 0.85, "mitt": gn, "hog": gn * 1.15,
                   "text": f"√(22,5 × vinst per aktie × eget kapital per aktie) – Benjamin Grahams gräns för en försiktig investerare "
                           f"(P/E 15 × P/B 1,5). Passar stabila bolag, missar tillväxtbolag."})

    # 6. Utdelningsmodell
    u = r.get("utdelning", {})
    dps, dg5 = u.get("dps"), u.get("dg5")
    if _ok(dps) and (u.get("andel") or 0) < 1.0:
        gr_ = min(max(dg5 if dg5 is not None else tg, 0.0), wacc - 0.02, 0.06)
        if wacc - gr_ > 0.015:
            mitt = dps * (1 + gr_) / (wacc - gr_)
            ut.append({"namn": "Utdelningsmodell (Gordon)", "lag": dps * (1 + gr_) / (wacc + 0.01 - gr_),
                       "mitt": mitt, "hog": dps * (1 + gr_) / max(wacc - 0.01 - gr_, 0.01),
                       "text": f"Nästa års utdelning ({dps * (1 + gr_):.2f}) delat med avkastningskrav minus evig utdelningstillväxt "
                               f"({gr_:.1%}). Intervallet visar ±1 procentenhet i avkastningskrav."})

    # 7. Analytikerna
    an = d.get("analytiker") or {}
    info = d.get("info") or {}
    lo, med, mean, hi = (an.get("low") or info.get("targetLowPrice"), an.get("median") or info.get("targetMedianPrice"),
                         an.get("mean") or info.get("targetMeanPrice"), an.get("high") or info.get("targetHighPrice"))
    if _ok(lo, hi) and _ok(mean or med):
        n = info.get("numberOfAnalystOpinions")
        ut.append({"namn": "Analytikernas riktkurs", "lag": lo, "mitt": med or mean, "hog": hi, "analytiker": True, "snitt": mean,
                   "text": f"Lägsta, median och högsta riktkurs" + (f" från {n} analytiker" if n else "") +
                           (f". Rekommendation: {info.get('recommendationKey')}" if info.get("recommendationKey") else "") + "."})
    return [m for m in ut if all(np.isfinite([m["lag"], m["mitt"], m["hog"]]))]


def sammanvag(metod: list, pris: float, fundamenta: float | None, kvalitet: float | None) -> dict:
    fund = [m for m in metod if not m.get("analytiker")]
    an = [m for m in metod if m.get("analytiker")]
    if not fund and not an:
        return {}
    if fund:
        mitt_f = float(np.median([m["mitt"] for m in fund]))
        lag = float(np.median([m["lag"] for m in fund]))
        hog = float(np.median([m["hog"] for m in fund]))
    else:
        mitt_f, lag, hog = an[0]["mitt"], an[0]["lag"], an[0]["hog"]
    mitt = 0.75 * mitt_f + 0.25 * an[0]["mitt"] if (an and fund) else mitt_f
    upp = mitt / pris - 1 if pris else None
    fu = fundamenta if fundamenta is not None else 3.0
    if upp is None:
        beslut = None
    elif upp < -0.25 and fu < 3:
        beslut = 0
    elif upp < -0.10:
        beslut = 1
    elif upp >= 0.15 and fu >= 3.5:
        beslut = 4
    elif upp >= 0.15 or (upp >= 0 and fu >= 3.5):
        beslut = 3
    else:
        beslut = 2
    varning = None
    if upp is not None and upp > 0.25 and kvalitet is not None and kvalitet < 2.5:
        varning = ("Möjlig värdefälla: aktien ser billig ut men kvalitetsbetyget är lågt. Billigt kan vara billigt av en anledning "
                   "(Piotroski 2000).")
    spridning = (max(m["mitt"] for m in metod) / max(min(m["mitt"] for m in metod), 1e-9)) if len(metod) >= 2 else None
    return {"mitt": mitt, "mitt_fund": mitt_f, "lag": lag, "hog": hog, "uppsida": upp, "beslut": beslut,
            "omdome": OMDOMEN[beslut] if beslut is not None else None, "varning": varning, "spridning": spridning,
            "inom": lag <= pris <= hog if pris else None}
