"""Vyn "Billig eller dyr?".

1. Väljer det värderingsmått som passar bolaget bäst (P/E, framåt-P/E eller P/S).
2. Räknar fram måttets historik de senaste 5 åren och delar in den i fem zoner
   (percentil 10/30/70/90): mycket attraktiv, attraktiv, rimlig, dyr, mycket dyr.
3. Översätter zonerna till pris per aktie och visar var kursen ligger idag.
"""
import numpy as np
import pandas as pd

import fundamenta as F

ZONER = ["Mycket attraktiv", "Attraktiv", "Rimlig", "Dyr", "Mycket dyr"]
PERCENTILER = [10, 30, 70, 90]


def _naiv(idx):
    idx = pd.DatetimeIndex(idx)
    return idx.tz_localize(None) if idx.tz is not None else idx


def _kurser(d, ar=5):
    hist = d["hist"]
    if hist.empty:
        return pd.Series(dtype=float)
    c = hist["Close"].copy()
    c.index = _naiv(c.index).normalize()
    return c[c.index > c.index.max() - pd.DateOffset(years=ar)]


def _prognos(df, rad, kol="avg"):
    if df is None or df.empty or rad not in df.index or kol not in df.columns:
        return None
    x = df.loc[rad, kol]
    return float(x) if pd.notna(x) else None


def eps_rullande(d):
    """Vinst per aktie, rullande 12 mån, från rapporterade kvartal (justerad EPS enligt Yahoo)."""
    ed = d["rapportdatum"]
    if ed.empty or "Reported EPS" not in ed.columns:
        return pd.Series(dtype=float)
    s = ed["Reported EPS"].dropna().astype(float)
    s.index = _naiv(s.index).normalize()
    s = s[~s.index.duplicated()].sort_index()
    return s.rolling(4).sum().dropna()


def oms_per_aktie(d):
    """Omsättning per aktie per räkenskapsår (från årsrapporterna)."""
    ia = d["ia"]
    ut = {}
    for i, c in enumerate(F._cols(ia)):
        rev, sh = F.v(ia, F.K["rev"], i), F.v(ia, F.K["dshares"], i)
        if rev and sh:
            ut[pd.Timestamp(c)] = rev / sh
    return pd.Series(ut).sort_index()


def multipel_historik(d, namnare):
    """Daglig multipel = kurs / senast kända värde av nämnaren."""
    c = _kurser(d)
    if c.empty or namnare.empty:
        return pd.Series(dtype=float)
    df = pd.merge_asof(c.to_frame("p"), namnare.to_frame("x").sort_index(),
                       left_index=True, right_index=True)
    m = (df["p"] / df["x"])[(df["x"] > 0)].dropna()
    return m[(m > 0) & (m < 300)]


def matt_tabell(d, g, val):
    """Alla mått, senaste 12 mån och framåt, med bedömning om de går att använda."""
    eps_f = _prognos(d["eps_prognos"], "0y")
    rev_f = _prognos(d["oms_prognos"], "0y")
    pris, aktier, mcap = g["pris"], g["aktier"], g["mcap"]

    def ok(x):
        return x is not None and 0 < x < 100

    rader = [
        ("P/S", val["ps"], F.div(mcap, rev_f)),
        ("P/E", val["pe"], F.div(pris, eps_f) if eps_f and eps_f > 0 else None),
        ("P/FCF", F.div(mcap, g["fcf"]) if (g["fcf"] or 0) > 0 else None, None),
        ("EV/EBIT", val["ev_ebit"], None),
    ]
    return [{"matt": n, "bakåt": t, "framåt": f, "ok_b": ok(t), "ok_f": ok(f)} for n, t, f in rader], eps_f


def valj_matt(d, g, val):
    """Väljer mått och bas (nämnare) för zonerna. Returnerar en dict med motivering."""
    eps_hist = eps_rullande(d)
    eps_ttm = float(eps_hist.iloc[-1]) if not eps_hist.empty else g["eps_ttm"]
    eps_f = _prognos(d["eps_prognos"], "0y")

    if eps_ttm and eps_ttm > 0 and not eps_hist.empty:
        if eps_f and eps_f > 0 and abs(eps_f / eps_ttm - 1) > 0.20:
            riktning = "stiga" if eps_f > eps_ttm else "falla"
            return {"matt": "P/E", "typ": "framåt", "bas": eps_f, "namnare": eps_hist,
                    "motiv": f"Vinsten väntas {riktning} {abs(eps_f / eps_ttm - 1):.0%} i år. "
                             "Då ger P/E på årets förväntade vinst en rättvisare bild än den senaste vinsten."}
        return {"matt": "P/E", "typ": "bakåt", "bas": eps_ttm, "namnare": eps_hist,
                "motiv": "Bolaget har positiv och någorlunda stabil vinst, så P/E på de senaste "
                         "12 månadernas vinst fungerar bra."}
    ops = oms_per_aktie(d)
    if not ops.empty and g["rev"] and g["aktier"]:
        return {"matt": "P/S", "typ": "bakåt", "bas": g["rev"] / g["aktier"], "namnare": ops,
                "motiv": "Bolaget saknar stabil vinst, därför värderas det på försäljningen (P/S)."}
    return None


def zoner(hist):
    if len(hist) < 120:  # minst ca ett halvår handelsdagar
        return None
    return [float(x) for x in np.percentile(hist.values, PERCENTILER)]


def zon_for(varde, gr):
    for i, g in enumerate(gr):
        if varde < g:
            return i
    return len(gr)


def analys(d, g, val):
    tabell, eps_f = matt_tabell(d, g, val)
    val_m = valj_matt(d, g, val)
    ut = {"tabell": tabell, "val": val_m, "hist": pd.Series(dtype=float), "gr": None}
    if not val_m or not g["pris"]:
        return ut
    hist = multipel_historik(d, val_m["namnare"])
    gr = zoner(hist)
    ut.update(hist=hist, gr=gr)
    if not gr:
        return ut
    nu = g["pris"] / val_m["bas"]
    ut["nu_multipel"] = nu
    ut["median"] = float(np.median(hist.values))
    ut["zon"] = zon_for(nu, gr)
    ut["pris_gr"] = [x * val_m["bas"] for x in gr]
    # Vart multipeln går om kursen står still och prognoserna slår in
    fram = []
    if val_m["matt"] == "P/E":
        for rad, manader, namn in [("0y", 6, "i år"), ("+1y", 18, "nästa år")]:
            e = _prognos(d["eps_prognos"], rad)
            if e and e > 0:
                fram.append({"datum": hist.index.max() + pd.DateOffset(months=manader),
                             "multipel": g["pris"] / e, "namn": namn})
    ut["fram"] = fram
    return ut
