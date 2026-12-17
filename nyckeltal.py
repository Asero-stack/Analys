"""Nyckeltal som tidsserier – per kvartal, rullande 12 månader (R12) eller per år.

Den enda källan för alla nyckeltal i appen: flikarna i Aktieanalys, faktorbetygen och
nyckeltalstabellen i Screening hämtar sina siffror härifrån, så att inget räknas på två sätt.
"""
import numpy as np
import pandas as pd

import fundamenta as F

# nyckel: (namn, flik, format, högre är bättre, förklaring)
MATT = {
    # Lönsamhet
    "ebitda_m": ("EBITDA-marginal", "Lönsamhet", "pct", True, "Rörelseresultat före av- och nedskrivningar delat med omsättningen."),
    "ebit_m": ("EBIT-marginal", "Lönsamhet", "pct", True, "Rörelseresultat delat med omsättningen – hur mycket av varje krona som blir rörelsevinst."),
    "pretax_m": ("Vinstmarginal före skatt", "Lönsamhet", "pct", True, "Resultat före skatt delat med omsättningen. Påverkas även av räntor och finansiella poster."),
    "netto_m": ("Nettomarginal", "Lönsamhet", "pct", True, "Nettovinst delat med omsättningen."),
    "brutto_m": ("Bruttomarginal", "Lönsamhet", "pct", True, "Bruttoresultat delat med omsättningen. Hög och stabil bruttomarginal tyder på prissättningsmakt."),
    "roe": ("ROE", "Lönsamhet", "pct", True, "Avkastning på eget kapital: nettovinst (R12) delat med eget kapital."),
    "roic": ("ROIC", "Lönsamhet", "pct", True, "Avkastning på investerat kapital: rörelseresultat efter skatt delat med eget kapital plus nettoskuld. Över 15 % tyder på en vallgrav."),
    "roce": ("ROCE", "Lönsamhet", "pct", True, "Avkastning på sysselsatt kapital: rörelseresultat delat med totala tillgångar minus kortfristiga skulder."),
    "kapoms": ("Kapitalomsättning", "Lönsamhet", "x", True, "Omsättning (R12) delat med totala tillgångar – hur effektivt tillgångarna används."),
    "fcf_m": ("FCF-marginal", "Lönsamhet", "pct", True, "Fritt kassaflöde delat med omsättningen."),
    "cfo_ni": ("Kassaomvandling", "Lönsamhet", "x", True, "Kassaflöde från verksamheten delat med nettovinsten. Över 1 = vinsten backas upp av pengar (vinstkvalitet)."),
    # Tillväxt
    "rev": ("Omsättning", "Tillväxt", "belopp", True, "Försäljning under perioden."),
    "rev_g": ("Omsättningstillväxt", "Tillväxt", "pct", True, "Mot samma period ett år tidigare."),
    "ebit": ("Rörelseresultat (EBIT)", "Tillväxt", "belopp", True, "Rörelseresultat under perioden."),
    "ebit_g": ("Rörelseresultat, tillväxt", "Tillväxt", "pct", True, "Mot samma period ett år tidigare."),
    "eps": ("Vinst per aktie", "Tillväxt", "tal", True, "Nettovinst per aktie (utspädd)."),
    "eps_g": ("Vinsttillväxt", "Tillväxt", "pct", True, "Vinst per aktie mot samma period ett år tidigare."),
    # Finansiell styrka
    "netdebt": ("Nettoskuld", "Finansiell styrka", "belopp", False, "Räntebärande skulder minus kassa. Negativ = nettokassa."),
    "nd_eq": ("Skuldsättningsgrad", "Finansiell styrka", "x", False, "Nettoskuld delat med eget kapital. Negativ = nettokassa."),
    "nd_ebitda": ("Nettoskuld/EBITDA", "Finansiell styrka", "x", False, "Hur många års EBITDA det tar att betala skulden. Under 2 är tryggt, över 3–4 riskabelt."),
    "soliditet": ("Soliditet", "Finansiell styrka", "pct", True, "Eget kapital delat med totala tillgångar."),
    "kasslik": ("Kassalikviditet", "Finansiell styrka", "x", True, "Omsättningstillgångar utom lager delat med kortfristiga skulder. Över 1 är tryggt."),
    "rtack": ("Räntetäckningsgrad", "Finansiell styrka", "x", True, "Rörelseresultat delat med räntekostnader. Över 5 är tryggt."),
    # Värdering
    "pe": ("P/E-tal", "Värdering", "x", False, "Kurs delat med vinst per aktie (R12)."),
    "ps": ("P/S-tal", "Värdering", "x", False, "Börsvärde delat med omsättning (R12)."),
    "pb": ("P/B-tal", "Värdering", "x", False, "Börsvärde delat med eget kapital. Viktigast för banker och fastighetsbolag."),
    "ev_ebit": ("EV/EBIT", "Värdering", "x", False, "Företagsvärde (börsvärde + nettoskuld) delat med rörelseresultatet (R12)."),
    "ev_ebitda": ("EV/EBITDA", "Värdering", "x", False, "Företagsvärde delat med EBITDA (R12)."),
    "ev_s": ("EV/Omsättning", "Värdering", "x", False, "Företagsvärde delat med omsättningen (R12)."),
    "p_fcf": ("P/FCF", "Värdering", "x", False, "Börsvärde delat med fritt kassaflöde (R12)."),
    "peg": ("PEG-tal", "Värdering", "x", False, "P/E delat med vinsttillväxten i procent. Under 1 = billigt i förhållande till tillväxten (Lynch)."),
    # Utdelning
    "dps": ("Utdelning per aktie", "Utdelning", "tal", True, "Utbetald utdelning under perioden."),
    "direkt": ("Direktavkastning", "Utdelning", "pct", True, "Utdelning senaste 12 månaderna delat med kursen."),
    "andel": ("Utdelningsandel", "Utdelning", "pct", None, "Utbetald utdelning delat med nettovinsten (R12). Under 70 % och täckt av kassaflödet är hållbart."),
    "aktier": ("Antal aktier (miljoner)", "Utdelning", "tal", False, "Sjunkande antal = återköp, stigande = utspädning."),
    "aterkop": ("Återköp", "Utdelning", "belopp", True, "Pengar som lagts på att köpa tillbaka egna aktier."),
}
FLIKAR = ["Lönsamhet", "Tillväxt", "Finansiell styrka", "Värdering", "Utdelning"]

FLODEN = {"rev": "rev", "gp": "gp", "ebit": "ebit", "ebitda": "ebitda", "ni": "ni", "pretax": "pretax", "eps": "eps",
          "interest": "interest", "tax": "tax", "da": "da"}
KF = {"cfo": "cfo", "capex": "capex", "fcf": "fcf", "divpaid": "divpaid", "buyback": "buyback"}
BAL = ["eq", "ta", "debt", "cash", "lt_inv", "ca", "cl", "inv"]


def _naiv(idx):
    idx = pd.DatetimeIndex(idx)
    return (idx.tz_localize(None) if idx.tz is not None else idx).normalize()


def rad(df, keys) -> pd.Series:
    """En rad ur en Yahoo-tabell som tidsserie (äldst först)."""
    if df is None or df.empty:
        return pd.Series(dtype=float)
    for k in ([keys] if isinstance(keys, str) else keys):
        if k in df.index:
            s = df.loc[k]
            if isinstance(s, pd.DataFrame):
                s = s.iloc[0]
            s = pd.to_numeric(s, errors="coerce")
            s.index = _naiv(s.index)
            s = s[~s.index.duplicated()].sort_index()
            if s.notna().any():
                return s.astype(float)
    return pd.Series(dtype=float)


def _tabell(d, kallor, nycklar):
    ut = {}
    for n in nycklar:
        s = pd.Series(dtype=float)
        for kalla in kallor:
            s2 = rad(d.get(kalla), F.K[n])
            s = s.combine_first(s2) if not s.empty else s2
        if not s.empty:
            ut[n] = s
    df = pd.DataFrame(ut)
    df.index = pd.DatetimeIndex(df.index)
    df = df[~df.index.duplicated(keep="last")].sort_index()
    for n in nycklar:
        if n not in df:
            df[n] = np.nan
    return df


def _kvartal_eps(d, eps_stmt):
    """Kvartals-EPS: rapporterna först, sedan Yahoos rapporthistorik (≈10 år) bakåt."""
    eps_stmt.index = pd.DatetimeIndex(eps_stmt.index)
    ed = d.get("rapportdatum")
    if ed is None or ed.empty or "Reported EPS" not in ed.columns:
        return eps_stmt
    s = ed["Reported EPS"].dropna().astype(float)
    if s.empty:
        return eps_stmt
    idx = _naiv(s.index) - pd.Timedelta(days=40)
    s.index = idx.to_period("Q").to_timestamp(how="end").normalize()
    s = s[~s.index.duplicated()].sort_index()
    if eps_stmt.empty:
        return s
    # Rapportens kvartalsslut kan avvika några dagar – matcha på kvartal
    stmt = eps_stmt.copy()
    stmt.index = stmt.index.to_period("Q").to_timestamp(how="end").normalize()
    stmt = stmt[~stmt.index.duplicated(keep="last")]
    ut = stmt.combine_first(s).sort_index()
    return ut[~ut.index.duplicated(keep="last")]


def _r12(df):
    """Rullande summa av fyra kvartal i följd (NaN om ett kvartal saknas eller det är glapp)."""
    q = df.index.to_series().diff().dt.days
    ok = (q <= 100) & (q.shift(1) <= 100) & (q.shift(2) <= 100)
    r = df.rolling(4, min_periods=4).sum()
    return r[ok.reindex(r.index).fillna(False).values]


def _kurs_vid(hist, datum):
    if hist is None or hist.empty:
        return pd.Series(np.nan, index=datum)
    c = hist["Close"].copy()
    c.index = _naiv(c.index)
    c = c[~c.index.duplicated()].sort_index()
    ut = []
    for dtm in datum:
        fore = c[c.index <= dtm]
        ut.append(float(fore.iloc[-1]) if len(fore) and (dtm - fore.index[-1]).days < 10 else np.nan)
    return pd.Series(ut, index=datum)


def _utdelningar(d):
    s = d.get("utdelningar")
    if not isinstance(s, pd.Series) or s.empty:
        return pd.Series(dtype=float)
    s = s.copy()
    s.index = _naiv(s.index)
    return s.sort_index()


def _sk(a, b):
    """Säker division för serier."""
    b = b.where(b != 0)
    return a / b


def berakna(d: dict, frek: str = "Q", ar: int = 3) -> pd.DataFrame:
    """Tabell med alla nyckeltal per period (rader = periodslut, äldst först). frek: Q, R12 eller Y."""
    if frek == "Y":
        fl = _tabell(d, ["ia"], list(FLODEN)).join(_tabell(d, ["ca"], list(KF)), how="outer")
        fl["dshares"] = rad(d.get("ia"), F.K["dshares"])
        bal = _tabell(d, ["ba"], BAL)
        r12 = fl.copy()
        bas = fl.copy()
    else:
        fl = _tabell(d, ["iq"], list(FLODEN)).join(_tabell(d, ["cq"], list(KF)), how="outer")
        fl["dshares"] = rad(d.get("iq"), F.K["dshares"])
        eps = _kvartal_eps(d, fl["eps"].dropna() if "eps" in fl else pd.Series(dtype=float))
        if not fl.empty:
            fl.index = fl.index.to_period("Q").to_timestamp(how="end").normalize()
            fl = fl[~fl.index.duplicated(keep="last")]
        eps = eps[~eps.index.duplicated(keep="last")]
        fl = fl.reindex(fl.index.union(eps.index))
        fl["eps"] = fl["eps"].combine_first(eps) if "eps" in fl else eps
        fl = fl.sort_index()
        bal = _tabell(d, ["bq"], BAL)
        if not bal.empty:
            bal.index = bal.index.to_period("Q").to_timestamp(how="end").normalize()
            bal = bal[~bal.index.duplicated(keep="last")]
        sumcols = [c for c in fl.columns if c != "dshares"]
        r12 = _r12(fl[sumcols])
        r12["dshares"] = fl["dshares"]
        bas = fl if frek == "Q" else r12
    if fl.empty:
        return pd.DataFrame()
    for t in (fl, r12, bas):
        if "ebitda" in t and "ebit" in t and "da" in t:
            t["ebitda"] = t["ebitda"].combine_first(t["ebit"] + t["da"].abs())
        if "fcf" in t and "cfo" in t and "capex" in t:
            t["fcf"] = t["fcf"].combine_first(t["cfo"] + t["capex"])
    idx = bas.index
    bal = bal.reindex(idx)
    r = r12.reindex(idx)
    b = bas.reindex(idx)
    ut = pd.DataFrame(index=idx)
    g = lambda df, k: df[k] if k in df else pd.Series(np.nan, index=idx)

    # Lönsamhet (marginaler på perioden, avkastning på R12)
    ut["ebitda_m"] = _sk(g(b, "ebitda"), g(b, "rev"))
    ut["ebit_m"] = _sk(g(b, "ebit"), g(b, "rev"))
    ut["pretax_m"] = _sk(g(b, "pretax"), g(b, "rev"))
    ut["netto_m"] = _sk(g(b, "ni"), g(b, "rev"))
    ut["brutto_m"] = _sk(g(b, "gp"), g(b, "rev"))
    eq, ta = g(bal, "eq"), g(bal, "ta")
    cash = g(bal, "cash").fillna(0) + g(bal, "lt_inv").fillna(0)
    netdebt = g(bal, "debt").fillna(0) - cash
    netdebt[eq.isna() & g(bal, "debt").isna()] = np.nan
    skatt = _sk(g(r, "tax"), g(r, "pretax")).clip(0, 0.4).fillna(0.21)
    ic = eq + netdebt
    ut["roe"] = _sk(g(r, "ni"), eq.where(eq > 0))
    ut["roic"] = _sk(g(r, "ebit") * (1 - skatt), ic.where(ic > 0))
    ut["roce"] = _sk(g(r, "ebit"), (ta - g(bal, "cl")).where(lambda x: x > 0))
    ut["kapoms"] = _sk(g(r, "rev"), ta)
    ut["fcf_m"] = _sk(g(b, "fcf"), g(b, "rev"))
    ut["cfo_ni"] = _sk(g(r, "cfo"), g(r, "ni").where(lambda x: x > 0))

    # Tillväxt
    steg = 1 if frek == "Y" else 4
    ut["rev"] = g(b, "rev")
    ut["ebit"] = g(b, "ebit")
    ut["eps"] = g(b, "eps")

    def yoy(s):
        f = s.shift(steg)
        dagar = pd.Series(s.index, index=s.index).diff(steg).dt.days
        ok = dagar.between(330, 400) if frek != "Y" else dagar.between(300, 430)
        return ((s - f) / f.abs()).where(ok & (f.abs() > 0))
    ut["rev_g"] = yoy(ut["rev"])
    ut["ebit_g"] = yoy(ut["ebit"])
    ut["eps_g"] = yoy(ut["eps"])

    # Finansiell styrka
    ut["netdebt"] = netdebt
    ut["nd_eq"] = _sk(netdebt, eq.where(eq > 0))
    ut["nd_ebitda"] = _sk(netdebt, g(r, "ebitda").where(lambda x: x > 0))
    ut["soliditet"] = _sk(eq, ta)
    ut["kasslik"] = _sk(g(bal, "ca") - g(bal, "inv").fillna(0), g(bal, "cl"))
    ut["rtack"] = _sk(g(r, "ebit"), g(r, "interest").abs())

    # Värdering (kurs vid periodens slut)
    kurs = _kurs_vid(d.get("hist"), idx)
    aktier = g(b, "dshares").ffill()
    info = d.get("info") or {}
    aktier = aktier.fillna(info.get("sharesOutstanding") or np.nan)
    eps12 = g(r, "eps") if frek != "Y" else g(b, "eps")
    if frek != "Y":  # EPS R12 direkt ur kvartalen även där rapporterna saknas
        eps12 = eps12.combine_first(_r12(fl[["eps"]])["eps"].reindex(idx))
    mcap = kurs * aktier
    ev = mcap + netdebt
    ut["pe"] = _sk(kurs, eps12.where(eps12 > 0))
    ut["ps"] = _sk(mcap, g(r, "rev"))
    ut["pb"] = _sk(mcap, eq.where(eq > 0))
    ut["ev_ebit"] = _sk(ev, g(r, "ebit").where(lambda x: x > 0))
    ut["ev_ebitda"] = _sk(ev, g(r, "ebitda").where(lambda x: x > 0))
    ut["ev_s"] = _sk(ev, g(r, "rev"))
    ut["p_fcf"] = _sk(mcap, g(r, "fcf").where(lambda x: x > 0))
    eps_g12 = (eps12 - eps12.shift(steg)) / eps12.shift(steg).abs()
    ut["peg"] = _sk(ut["pe"], (eps_g12 * 100).where(eps_g12 > 0))

    # Utdelning
    div = _utdelningar(d)
    langd = 365 if frek != "Q" else 91
    ut["dps"] = [float(div[(div.index > t - pd.Timedelta(days=langd)) & (div.index <= t)].sum()) if len(div) else np.nan for t in idx]
    dps12 = pd.Series([float(div[(div.index > t - pd.Timedelta(days=365)) & (div.index <= t)].sum()) if len(div) else np.nan
                       for t in idx], index=idx)
    ut["direkt"] = _sk(dps12, kurs)
    ut["andel"] = _sk(g(r, "divpaid").abs(), g(r, "ni").where(lambda x: x > 0))
    ut["aktier"] = g(b, "dshares") / 1e6
    ut["aterkop"] = g(b, "buyback").abs()
    ut["_kurs"], ut["_mcap"], ut["_ev"] = kurs, mcap, ev

    ut = ut.replace([np.inf, -np.inf], np.nan)
    gr = pd.Timestamp.now().normalize() - pd.DateOffset(years=ar) - pd.Timedelta(days=45)
    ut = ut[ut.index >= gr]
    return ut.dropna(how="all", subset=[c for c in ut.columns if not c.startswith("_")])


def etikett(t: pd.Timestamp, frek: str) -> str:
    if frek == "Y":
        return str(t.year)
    return f"Q{(t.month - 1) // 3 + 1}-{str(t.year)[2:]}"


def senaste(d: dict) -> dict:
    """Senaste värdet för varje nyckeltal (R12, annars år). Används av betyg och screening."""
    ut = {}
    for frek in ("R12", "Y"):
        try:
            t = berakna(d, frek, ar=3)
        except Exception:
            continue
        for k in MATT:
            if k not in ut and k in t and t[k].notna().any():
                ut[k] = float(t[k].dropna().iloc[-1])
    # Kurskänsliga mått räknas om på dagens kurs
    g = F.grunddata(d)
    info = d.get("info") or {}
    if g.get("pris"):
        for k, v in F.vardering(d, g).items():
            if k in ("pe", "ps", "pb", "ev_ebit", "ev_ebitda") and v is not None:
                ut[k] = v
        if ut.get("eps_g") and ut.get("pe") and ut["eps_g"] > 0:
            ut["peg"] = ut["pe"] / (ut["eps_g"] * 100)
        if g.get("ev") and g.get("rev"):
            ut["ev_s"] = g["ev"] / g["rev"]
    ut["pe_fram"] = info.get("forwardPE")
    ut["mcap"] = g.get("mcap")
    return ut
