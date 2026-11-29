"""Beräkningar för fundamentalprotokollet (14 avsnitt).

Rena funktioner utan nätverk: de tar emot det som data.hamta() returnerar.
Saknas en siffra blir resultatet None, och appen visar "saknas".
"""
import math

import numpy as np
import pandas as pd

# ---------- Hjälpfunktioner ----------

def _cols(df):
    if df is None or df.empty:
        return []
    return sorted(df.columns, reverse=True)  # senaste först


def v(df, keys, i=0):
    """Värde för första matchande rad i kolumn i (0 = senaste)."""
    cols = _cols(df)
    if i >= len(cols):
        return None
    if isinstance(keys, str):
        keys = [keys]
    for k in keys:
        if k in df.index:
            x = df.loc[k, cols[i]]
            if isinstance(x, pd.Series):
                x = x.iloc[0]
            if pd.notna(x):
                return float(x)
    return None


def ttm(dfq, keys):
    """Summa av de fyra senaste kvartalen (rullande 12 månader)."""
    vals = [v(dfq, keys, i) for i in range(4)]
    if any(x is None for x in vals):
        return None
    return float(sum(vals))


def div(a, b):
    if a is None or b is None or b == 0:
        return None
    return a / b


def chg(new, old):
    if new is None or old is None or old == 0:
        return None
    return new / old - 1


def cagr(new, old, years):
    if new is None or old is None or old <= 0 or new <= 0 or years <= 0:
        return None
    return (new / old) ** (1 / years) - 1


K = {
    "rev": ["Total Revenue", "Operating Revenue"],
    "gp": ["Gross Profit"],
    "ebit": ["EBIT", "Operating Income"],
    "opinc": ["Operating Income", "EBIT"],
    "ebitda": ["EBITDA", "Normalized EBITDA"],
    "ni": ["Net Income", "Net Income Common Stockholders"],
    "eps": ["Diluted EPS", "Basic EPS"],
    "dshares": ["Diluted Average Shares", "Basic Average Shares"],
    "tax": ["Tax Provision"],
    "pretax": ["Pretax Income"],
    "interest": ["Interest Expense", "Interest Expense Non Operating"],
    "sga": ["Selling General And Administration"],
    "ta": ["Total Assets"],
    "ca": ["Current Assets"],
    "cl": ["Current Liabilities"],
    "tl": ["Total Liabilities Net Minority Interest", "Total Liabilities"],
    "eq": ["Stockholders Equity", "Common Stock Equity", "Total Equity Gross Minority Interest"],
    "debt": ["Total Debt"],
    "ltdebt": ["Long Term Debt", "Long Term Debt And Capital Lease Obligation"],
    "cash": ["Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents"],
    "lt_inv": ["Investmentin Financial Assets", "Available For Sale Securities", "Long Term Equity Investment"],
    "inv": ["Inventory"],
    "ar": ["Accounts Receivable", "Receivables"],
    "ppe": ["Net PPE"],
    "intang": ["Goodwill And Other Intangible Assets", "Other Intangible Assets"],
    "goodwill": ["Goodwill"],
    "re": ["Retained Earnings"],
    "cfo": ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"],
    "capex": ["Capital Expenditure"],
    "fcf": ["Free Cash Flow"],
    "cfi": ["Investing Cash Flow", "Cash Flow From Continuing Investing Activities"],
    "cff": ["Financing Cash Flow", "Cash Flow From Continuing Financing Activities"],
    "divpaid": ["Cash Dividends Paid", "Common Stock Dividend Paid"],
    "buyback": ["Repurchase Of Capital Stock", "Common Stock Payments"],
    "da": ["Depreciation And Amortization", "Depreciation Amortization Depletion", "Reconciled Depreciation"],
}


def flow(d, key):
    """Flödesposter: rullande 12 mån om möjligt, annars senaste året."""
    q = {"rev": "iq", "gp": "iq", "ebit": "iq", "opinc": "iq", "ebitda": "iq", "ni": "iq",
         "tax": "iq", "pretax": "iq", "interest": "iq", "sga": "iq", "eps": "iq",
         "cfo": "cq", "capex": "cq", "fcf": "cq", "cfi": "cq", "cff": "cq",
         "divpaid": "cq", "buyback": "cq", "da": "cq"}
    src = q.get(key)
    if src:
        x = ttm(d[src], K[key])
        if x is not None:
            return x, "12 mån"
    a = {"iq": "ia", "cq": "ca"}.get(src, "ia")
    return v(d[a], K[key]), "senaste år"


def bal(d, key, i=0):
    """Balansposter: senaste kvartalet om det finns, annars senaste året."""
    x = v(d["bq"], K[key], i)
    return x if x is not None else v(d["ba"], K[key], i)


# ---------- Grunddata ----------

def grunddata(d):
    info = d["info"]
    pris = d.get("senaste_kurs") or info.get("currentPrice") or info.get("regularMarketPrice")
    if pris is None and not d["hist"].empty:
        pris = float(d["hist"]["Close"].iloc[-1])
    aktier = info.get("sharesOutstanding") or d.get("antal_aktier_fast") or bal(d, "dshares")
    mcap = pris * aktier if pris and aktier else info.get("marketCap")
    cash = bal(d, "cash") or 0.0
    lt_inv = bal(d, "lt_inv") or 0.0
    debt = bal(d, "debt") or 0.0
    netdebt = debt - cash - lt_inv
    ev = mcap + netdebt if mcap else None
    g = {
        "namn": info.get("longName") or info.get("shortName") or d["ticker"],
        "valuta": info.get("currency"),
        "rapportvaluta": info.get("financialCurrency"),
        "pris": pris, "aktier": aktier, "mcap": mcap, "netdebt": netdebt, "ev": ev,
        "cash": cash + lt_inv, "debt": debt,
        "senaste_rapport": _cols(d["bq"])[0] if _cols(d["bq"]) else (_cols(d["ba"])[0] if _cols(d["ba"]) else None),
        "senaste_ar": _cols(d["ba"])[0] if _cols(d["ba"]) else None,
    }
    g["valutavarning"] = bool(g["valuta"] and g["rapportvaluta"] and g["valuta"] != g["rapportvaluta"])
    for k in ["rev", "gp", "ebit", "ebitda", "ni", "cfo", "capex", "fcf", "cfi", "cff", "divpaid", "buyback", "da", "interest", "tax", "pretax"]:
        g[k], g[k + "_period"] = flow(d, k)
    if g["ebitda"] is None and g["ebit"] is not None and g["da"] is not None:
        g["ebitda"] = g["ebit"] + g["da"]
    if g["fcf"] is None and g["cfo"] is not None and g["capex"] is not None:
        g["fcf"] = g["cfo"] + g["capex"]  # capex är negativ hos Yahoo
    g["eps_ttm"] = ttm(d["iq"], K["eps"]) or v(d["ia"], K["eps"]) or info.get("trailingEps")
    return g


# ---------- Avsnitten ----------

def tillvaxt(d):
    ia = d["ia"]
    n = len(_cols(ia))
    ut = {}
    for key in ["rev", "ebit", "eps"]:
        now = v(ia, K[key], 0)
        ut[key] = {
            "1": chg(now, v(ia, K[key], 1)),
            "3": cagr(now, v(ia, K[key], 3), 3) if n > 3 else None,
            "max_ar": n - 1,
            "lang": cagr(now, v(ia, K[key], n - 1), n - 1) if n > 2 else None,
        }
    return ut


def lonsamhet(d, g):
    eq0, eq1 = v(d["ba"], K["eq"], 0), v(d["ba"], K["eq"], 1)
    eq_avg = (eq0 + eq1) / 2 if eq0 and eq1 else eq0
    taxrate = div(g["tax"], g["pretax"])
    taxrate = min(max(taxrate, 0), 0.4) if taxrate is not None else 0.21
    ic = (bal(d, "eq") or 0) + (g["debt"] or 0) - (g["cash"] or 0)
    nopat = g["ebit"] * (1 - taxrate) if g["ebit"] is not None else None
    return {
        "brutto": div(g["gp"], g["rev"]),
        "rorelse": div(g["ebit"], g["rev"]),
        "netto": div(g["ni"], g["rev"]),
        "roe": div(g["ni"], eq_avg),
        "roic": div(nopat, ic) if ic > 0 else None,
        "ic_negativt": ic <= 0,
        "bruttolons": div(g["gp"], bal(d, "ta")),
    }


def skulder(d, g):
    ca, cl, inv = bal(d, "ca"), bal(d, "cl"), bal(d, "inv") or 0
    interest = abs(g["interest"]) if g["interest"] else None
    return {
        "nd_ebitda": div(g["netdebt"], g["ebitda"]),
        "soliditet": div(bal(d, "eq"), bal(d, "ta")),
        "de": div(g["debt"], bal(d, "eq")),
        "rantetackning": div(g["ebit"], interest) if interest else None,
        "kassalikviditet": div((ca - inv) if ca is not None else None, cl),
    }


def kassaflode(d, g):
    ia, ba = d["ia"], d["ba"]
    sales_g = chg(v(ia, K["rev"], 0), v(ia, K["rev"], 1))
    return {
        "cfo": g["cfo"], "fcf": g["fcf"],
        "fcf_marg": div(g["fcf"], g["rev"]),
        "cfo_ni": div(g["cfo"], g["ni"]),
        "capex_rev": div(abs(g["capex"]) if g["capex"] is not None else None, g["rev"]),
        "lager_g": chg(v(ba, K["inv"], 0), v(ba, K["inv"], 1)),
        "kund_g": chg(v(ba, K["ar"], 0), v(ba, K["ar"], 1)),
        "forsalj_g": sales_g,
    }


def kapital(d, g):
    ia, ba = d["ia"], d["ba"]
    intang = v(ba, K["intang"]) or v(ba, K["goodwill"])
    return {
        "aktier_g": chg(v(ia, K["dshares"], 0), v(ia, K["dshares"], 1)),
        "aterkop": abs(g["buyback"]) if g["buyback"] else 0.0,
        "tillg_g": chg(v(ba, K["ta"], 0), v(ba, K["ta"], 1)),
        "immat_andel": div(intang, v(ba, K["ta"])),
    }


def utdelning(d, g):
    info = d["info"]
    divs = d["utdelningar"]
    dps = None
    if isinstance(divs, pd.Series) and not divs.empty:
        idx = divs.index.tz_localize(None) if getattr(divs.index, "tz", None) is not None else divs.index
        s = pd.Series(divs.values, index=idx)
        last = s[s.index > s.index.max() - pd.Timedelta(days=365)]
        dps = float(last.sum()) if not last.empty else None
        yearly = s.groupby(s.index.year).sum()
        full = yearly.iloc[:-1] if len(yearly) > 1 else yearly
        dg5 = cagr(full.iloc[-1], full.iloc[-6], 5) if len(full) >= 6 else None
    else:
        dg5 = None
    dps = dps or info.get("dividendRate")
    utbet = (abs(g["divpaid"] or 0) + abs(g["buyback"] or 0))
    return {
        "dps": dps,
        "direkt": div(dps, g["pris"]),
        "andel": div(abs(g["divpaid"]) if g["divpaid"] else None, g["ni"]),
        "dg5": dg5,
        "agaravk": div(utbet, g["mcap"]),
    }


def vardering(d, g):
    info = d["info"]
    return {
        "pe": div(g["pris"], g["eps_ttm"]) if g["eps_ttm"] and g["eps_ttm"] > 0 else None,
        "pe_fram": info.get("forwardPE") or (div(g["pris"], info.get("forwardEps")) if info.get("forwardEps") else None),
        "ps": div(g["mcap"], g["rev"]),
        "pb": div(g["mcap"], bal(d, "eq")) if (bal(d, "eq") or 0) > 0 else None,
        "ev_ebit": div(g["ev"], g["ebit"]) if (g["ebit"] or 0) > 0 else None,
        "ev_ebitda": div(g["ev"], g["ebitda"]) if (g["ebitda"] or 0) > 0 else None,
        "fcf_yield": div(g["fcf"], g["mcap"]),
        "ebit_ev": div(g["ebit"], g["ev"]),
    }


def historisk_pe(d):
    """P/E vid varje årsbokslut, från kurs på bokslutsdagen och årets EPS."""
    hist, ia = d["hist"], d["ia"]
    if hist.empty or ia.empty:
        return []
    close = hist["Close"].copy()
    if getattr(close.index, "tz", None) is not None:
        close.index = close.index.tz_localize(None)
    ut = []
    for i, c in enumerate(_cols(ia)):
        eps = v(ia, K["eps"], i)
        before = close[close.index <= pd.Timestamp(c)]
        if eps and eps > 0 and not before.empty:
            ut.append((pd.Timestamp(c).year, float(before.iloc[-1]) / eps))
    return ut


def forvantningar(d, g):
    ut = {"overrask": None, "rapport_eps": None, "est_eps": None, "rev_1m": None, "rev_3m": None,
          "eps_fram": d["info"].get("forwardEps")}
    ed = d["rapportdatum"]
    if not ed.empty and "Reported EPS" in ed.columns:
        done = ed[ed["Reported EPS"].notna()].sort_index(ascending=False)
        if not done.empty:
            r = done.iloc[0]
            ut["rapport_eps"] = r.get("Reported EPS")
            ut["est_eps"] = r.get("EPS Estimate")
            s = r.get("Surprise(%)")
            ut["overrask"] = float(s) / 100 if pd.notna(s) else chg(ut["rapport_eps"], ut["est_eps"])
    et = d["eps_trend"]
    if not et.empty:
        row = "+1q" if "+1q" in et.index else (et.index[0] if len(et.index) else None)
        if row is not None:
            cur = et.loc[row].get("current")
            ut["rev_1m"] = chg(cur, et.loc[row].get("30daysAgo"))
            ut["rev_3m"] = chg(cur, et.loc[row].get("90daysAgo"))
    return ut


def insiders(d):
    df = d["insiders"]
    kop = salj = None
    if not df.empty:
        dfx = df.copy()
        datecol = "Start Date" if "Start Date" in dfx.columns else None
        if datecol:
            dates = pd.to_datetime(dfx[datecol], errors="coerce")
            dfx = dfx[dates > pd.Timestamp.now() - pd.Timedelta(days=365)]
        text = (dfx.get("Text", pd.Series("", index=dfx.index)).fillna("").astype(str) + " " +
                dfx.get("Transaction", pd.Series("", index=dfx.index)).fillna("").astype(str)).str.lower()
        kop = int(text.str.contains("purchase|buy").sum())
        salj = int(text.str.contains("sale|sell").sum())
    info = d["info"]
    return {"kop": kop, "salj": salj, "dagar_tacka": info.get("shortRatio"),
            "blank_andel": info.get("shortPercentOfFloat"), "insider_agande": info.get("heldPercentInsiders")}


def risk(d):
    hist = d["hist"]
    info = d["info"]
    ut = {"beta": info.get("beta"), "vol": None, "drawdown": None,
          "hog": info.get("fiftyTwoWeekHigh"), "lag": info.get("fiftyTwoWeekLow")}
    if not hist.empty and len(hist) > 30:
        c = hist["Close"].iloc[-252:]
        r = np.log(c / c.shift(1)).dropna()
        ut["vol"] = float(r.std() * math.sqrt(252))
        ut["drawdown"] = float((c / c.cummax() - 1).min())
        ut["hog"] = ut["hog"] or float(c.max())
        ut["lag"] = ut["lag"] or float(c.min())
    return ut


# ---------- Poängmodeller ----------

def piotroski(d):
    ia, ba, ca = d["ia"], d["ba"], d["ca"]
    ni0, ni1 = v(ia, K["ni"], 0), v(ia, K["ni"], 1)
    ta0, ta1, ta2 = v(ba, K["ta"], 0), v(ba, K["ta"], 1), v(ba, K["ta"], 2)
    cfo0 = v(ca, K["cfo"], 0)
    ta2 = ta2 or ta1
    roa0, roa1 = div(ni0, ta1), div(ni1, ta2)
    lev0, lev1 = div(v(ba, K["ltdebt"], 0) or 0, ta0), div(v(ba, K["ltdebt"], 1) or 0, ta1)
    cr0 = div(v(ba, K["ca"], 0), v(ba, K["cl"], 0))
    cr1 = div(v(ba, K["ca"], 1), v(ba, K["cl"], 1))
    sh0, sh1 = v(ia, K["dshares"], 0), v(ia, K["dshares"], 1)
    gm0 = div(v(ia, K["gp"], 0), v(ia, K["rev"], 0))
    gm1 = div(v(ia, K["gp"], 1), v(ia, K["rev"], 1))
    at0, at1 = div(v(ia, K["rev"], 0), ta1), div(v(ia, K["rev"], 1), ta2)

    def test(a, b, op):
        if a is None or b is None:
            return None
        return op(a, b)

    tests = [
        ("Positiv avkastning på tillgångar", test(roa0, 0, lambda a, b: a > b)),
        ("Positivt kassaflöde från verksamheten", test(cfo0, 0, lambda a, b: a > b)),
        ("Ökad avkastning på tillgångar", test(roa0, roa1, lambda a, b: a > b)),
        ("Kassaflöde större än vinst", test(div(cfo0, ta1), roa0, lambda a, b: a > b)),
        ("Minskad långfristig skuld / tillgångar", test(lev0, lev1, lambda a, b: a <= b)),
        ("Ökad likviditet (current ratio)", test(cr0, cr1, lambda a, b: a > b)),
        ("Ingen utspädning av aktier", test(sh0, sh1, lambda a, b: a <= b)),
        ("Ökad bruttomarginal", test(gm0, gm1, lambda a, b: a > b)),
        ("Ökad kapitalomsättning", test(at0, at1, lambda a, b: a > b)),
    ]
    known = [t for _, t in tests if t is not None]
    return {"poang": sum(1 for t in known if t), "mojliga": len(known), "tester": tests}


def altman(d, g):
    ba, ia = d["ba"], d["ia"]
    ta, tl = v(ba, K["ta"]), v(ba, K["tl"])
    if not ta or not tl or not g["mcap"]:
        return {"z": None}
    wc = (v(ba, K["ca"]) or 0) - (v(ba, K["cl"]) or 0)
    re = v(ba, K["re"])
    ebit = v(ia, K["ebit"]) or 0
    z = 1.2 * wc / ta + 3.3 * ebit / ta + 0.6 * g["mcap"] / tl + 1.0 * (v(ia, K["rev"]) or 0) / ta
    if re is not None:
        z += 1.4 * re / ta
    return {"z": z, "utan_re": re is None}


def beneish(d):
    ia, ba, ca = d["ia"], d["ba"], d["ca"]
    try:
        s0, s1 = v(ia, K["rev"], 0), v(ia, K["rev"], 1)
        dsri = (v(ba, K["ar"], 0) / s0) / (v(ba, K["ar"], 1) / s1)
        gmi = (v(ia, K["gp"], 1) / s1) / (v(ia, K["gp"], 0) / s0)
        aq = lambda i: 1 - (v(ba, K["ca"], i) + v(ba, K["ppe"], i)) / v(ba, K["ta"], i)
        aqi = aq(0) / aq(1)
        sgi = s0 / s1
        dep = lambda i: v(ca, K["da"], i) / (v(ca, K["da"], i) + v(ba, K["ppe"], i))
        depi = dep(1) / dep(0)
        sgai = (v(ia, K["sga"], 0) / s0) / (v(ia, K["sga"], 1) / s1)
        lvgi = (v(ba, K["tl"], 0) / v(ba, K["ta"], 0)) / (v(ba, K["tl"], 1) / v(ba, K["ta"], 1))
        tata = (v(ia, K["ni"], 0) - v(ca, K["cfo"], 0)) / v(ba, K["ta"], 0)
    except (TypeError, ZeroDivisionError):
        return {"m": None}
    m = (-4.84 + 0.92 * dsri + 0.528 * gmi + 0.404 * aqi + 0.892 * sgi + 0.115 * depi
         - 0.172 * sgai + 4.679 * tata - 0.327 * lvgi)
    return {"m": m}


# ---------- Fas och värdering ----------

FASER = {
    ("-", "-", "+"): "Uppstart", ("+", "-", "+"): "Tillväxt", ("+", "-", "-"): "Mognad",
    ("-", "-", "-"): "Omställning", ("+", "+", "+"): "Omställning", ("+", "+", "-"): "Omställning",
    ("-", "+", "+"): "Nedgång", ("-", "+", "-"): "Nedgång",
}


def fas(d):
    """Dickinson (2011): tecknen på kassaflöde från verksamhet, investering, finansiering."""
    ca = d["ca"]
    ut = []
    for i in range(min(4, len(_cols(ca)))):
        f = [v(ca, K[k], i) for k in ("cfo", "cfi", "cff")]
        if any(x is None for x in f):
            continue
        tecken = tuple("+" if x >= 0 else "-" for x in f)
        ut.append({"ar": pd.Timestamp(_cols(ca)[i]).year, "tecken": tecken, "fas": FASER[tecken], "floden": f})
    return ut


def dcf_varde(fcf, g, wacc, tg=0.03, ar=10):
    if fcf is None or wacc <= tg:
        return None
    pv, c = 0.0, fcf
    for t in range(1, ar + 1):
        c *= 1 + g
        pv += c / (1 + wacc) ** t
    return pv + c * (1 + tg) / (wacc - tg) / (1 + wacc) ** ar


def omvand_dcf(fcf, ev, wacc, tg=0.03, ar=10):
    """Vilken årlig FCF-tillväxt i 10 år motiverar dagens EV?"""
    if not fcf or fcf <= 0 or not ev or ev <= 0 or wacc <= tg:
        return None
    lo, hi = -0.5, 1.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if dcf_varde(fcf, mid, wacc, tg, ar) < ev:
            lo = mid
        else:
            hi = mid
    return mid


def billig_dyr(g, val, hist_pe, wacc, tg, tillvaxt_scen):
    ut = {"pe_snitt": None, "mot_historik": None, "dcf": [], "intervall": None, "implicit_g": None}
    pes = [p for _, p in hist_pe]
    if pes and val["pe"]:
        ut["pe_snitt"] = float(np.mean(pes))
        ut["mot_historik"] = val["pe"] / ut["pe_snitt"] - 1
    if g["fcf"] and g["fcf"] > 0 and g["aktier"]:
        for gr in tillvaxt_scen:
            ev = dcf_varde(g["fcf"], gr, wacc, tg)
            ut["dcf"].append((gr, (ev - g["netdebt"]) / g["aktier"]))
        vals = [x for _, x in ut["dcf"]]
        ut["intervall"] = (min(vals), max(vals))
        ut["implicit_g"] = omvand_dcf(g["fcf"], g["ev"], wacc, tg)
    # Omdöme
    poang = 0
    n = 0
    if ut["mot_historik"] is not None:
        n += 1
        poang += 1 if ut["mot_historik"] > 0.15 else (-1 if ut["mot_historik"] < -0.15 else 0)
    if ut["intervall"] and g["pris"]:
        n += 1
        lo, hi = ut["intervall"]
        poang += 1 if g["pris"] > hi else (-1 if g["pris"] < lo else 0)
    if val["fcf_yield"] is not None:
        n += 1
        poang += 1 if val["fcf_yield"] < 0.03 else (-1 if val["fcf_yield"] > 0.07 else 0)
    if n == 0:
        ut["omdome"] = None
    else:
        ut["omdome"] = "Dyr" if poang >= 2 else ("Billig" if poang <= -2 else "Rimlig")
    return ut


# ---------- Betyg per avsnitt ----------

def _betyg(poang, maxp):
    if maxp == 0:
        return "Saknas"
    r = poang / maxp
    return "Mycket bra" if r >= 0.8 else "Bra" if r >= 0.6 else "OK" if r >= 0.4 else "Svag"


def betyg(r):
    """Enkla, öppna tumregler. Justera trösklarna efter tycke."""
    def score(checks):
        known = [c for c in checks if c is not None]
        return _betyg(sum(known), len(known))

    t, l, s, k, val = r["tillvaxt"], r["lonsamhet"], r["skulder"], r["kassaflode"], r["vardering"]
    ut = {
        "tillvaxt": score([None if t["rev"]["1"] is None else t["rev"]["1"] > 0.05,
                           None if t["rev"]["3"] is None else t["rev"]["3"] > 0.05,
                           None if t["eps"]["3"] is None else t["eps"]["3"] > 0.07]),
        "lonsamhet": score([None if l["rorelse"] is None else l["rorelse"] > 0.15,
                            None if l["netto"] is None else l["netto"] > 0.08,
                            None if l["bruttolons"] is None else l["bruttolons"] > 0.3]),
        "skulder": score([None if s["nd_ebitda"] is None else s["nd_ebitda"] < 2,
                          None if s["kassalikviditet"] is None else s["kassalikviditet"] > 0.8,
                          None if s["rantetackning"] is None else s["rantetackning"] > 5]),
        "kassaflode": score([None if k["cfo_ni"] is None else k["cfo_ni"] > 0.9,
                             None if k["fcf_marg"] is None else k["fcf_marg"] > 0.05,
                             None if (k["lager_g"] is None or k["forsalj_g"] is None) else k["lager_g"] < k["forsalj_g"] + 0.2]),
        "kapital": score([None if r["kapital"]["aktier_g"] is None else r["kapital"]["aktier_g"] <= 0,
                          None if r["kapital"]["tillg_g"] is None else r["kapital"]["tillg_g"] < 0.2]),
        "vardering": {"Dyr": "Dyr", "Billig": "Billig", "Rimlig": "Rimlig", None: "Saknas"}[r["billig_dyr"]["omdome"]],
        "kvalitet": _betyg(r["piotroski"]["poang"], r["piotroski"]["mojliga"]),
    }
    return ut


def analysera(d, wacc=0.085, tg=0.03, scen=(0.04, 0.07, 0.10)):
    g = grunddata(d)
    r = {"g": g}
    r["tillvaxt"] = tillvaxt(d)
    r["lonsamhet"] = lonsamhet(d, g)
    r["skulder"] = skulder(d, g)
    r["kassaflode"] = kassaflode(d, g)
    r["kapital"] = kapital(d, g)
    r["utdelning"] = utdelning(d, g)
    r["vardering"] = vardering(d, g)
    r["hist_pe"] = historisk_pe(d)
    r["forvantningar"] = forvantningar(d, g)
    r["insiders"] = insiders(d)
    r["risk"] = risk(d)
    r["piotroski"] = piotroski(d)
    r["altman"] = altman(d, g)
    r["beneish"] = beneish(d)
    r["fas"] = fas(d)
    r["billig_dyr"] = billig_dyr(g, r["vardering"], r["hist_pe"], wacc, tg, scen)
    r["betyg"] = betyg(r)
    return r
