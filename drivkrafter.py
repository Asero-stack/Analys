"""Drivkrafter – vilka variabler hänger ihop med en tillgång, förändras sambandet och leder någon variabel kursen?

Allt räknas på förändringar (avkastning), inte på nivåer, för att undvika skensamband (Granger & Newbold 1974).
Prognosförmågan testas på data som inte användes när modellen togs fram (utvecklingsperiod 70 % / testperiod 30 %).
"""
import math

import numpy as np
import pandas as pd

# ---------- Variabler ----------

NAMN = {
    "^GSPC": "S&P 500", "^IXIC": "Nasdaq", "^NDX": "Nasdaq 100", "^OMX": "OMXS30", "^STOXX50E": "Euro Stoxx 50",
    "^GDAXI": "DAX", "^N225": "Nikkei 225", "^VIX": "Volatilitet (VIX)",
    "^TNX": "Ränta USA 10 år", "^IRX": "Ränta USA 3 mån", "^FVX": "Ränta USA 5 år", "^TYX": "Ränta USA 30 år",
    "DX-Y.NYB": "Dollarindex", "EURUSD=X": "EUR/USD", "SEK=X": "USD/SEK", "NOK=X": "USD/NOK",
    "EURSEK=X": "EUR/SEK", "DKK=X": "USD/DKK", "JPY=X": "USD/JPY", "CNY=X": "USD/CNY",
    "GC=F": "Guld", "SI=F": "Silver", "HG=F": "Koppar", "PL=F": "Platina", "BZ=F": "Olja Brent", "CL=F": "Olja WTI",
    "NG=F": "Naturgas (USA)", "TTF=F": "Naturgas (Europa, TTF)", "ZW=F": "Vete", "ZC=F": "Majs",
    "BTC-USD": "Bitcoin", "ETH-USD": "Ethereum",
    "XLE": "Sektor: energi", "XLK": "Sektor: teknik", "XLF": "Sektor: finans", "XLI": "Sektor: industri",
    "XLY": "Sektor: sällanköp", "XLP": "Sektor: dagligvaror", "XLV": "Sektor: hälsovård", "XLB": "Sektor: råvaror",
    "XLU": "Sektor: kraft", "XLRE": "Sektor: fastigheter", "SMH": "Halvledare", "XME": "Gruvbolag",
    "HYG": "High yield-obligationer (kreditrisk)", "TLT": "Långa statsobligationer", "TIP": "Realränteobligationer",
    "FRED:DFII10": "Realränta USA 10 år (FRED)", "FRED:T10Y2Y": "Räntekurva 10 år − 2 år (FRED)",
    "FRED:WALCL": "Feds balansräkning – likviditet (FRED)", "FRED:BAMLH0A0HYM2": "Kreditspread high yield (FRED)",
    "FRED:DGS2": "Ränta USA 2 år (FRED)",
    "HG=F/GC=F": "Koppar/guld – konjunkturmätare", "GC=F/SI=F": "Guld/silver-kvot",
}

# Serier som är räntor eller spreadar: förändringen mäts i procentenheter, inte i procent
RANTOR = {"^TNX", "^IRX", "^FVX", "^TYX", "FRED:DFII10", "FRED:T10Y2Y", "FRED:BAMLH0A0HYM2", "FRED:DGS2", "FRED:DGS10"}

# Kandidater när programmet själv letar efter fler variabler
KANDIDATER = [
    "^GSPC", "^IXIC", "^OMX", "^STOXX50E", "^N225", "^VIX", "^TNX", "^IRX", "DX-Y.NYB", "EURUSD=X", "SEK=X",
    "NOK=X", "EURSEK=X", "JPY=X", "GC=F", "SI=F", "HG=F", "BZ=F", "NG=F", "ZW=F", "BTC-USD",
    "XLE", "XLK", "XLF", "XLI", "XLY", "XLP", "XLV", "XLB", "SMH", "HYG", "TLT", "TIP",
    "FRED:DFII10", "FRED:T10Y2Y", "FRED:WALCL",
]

PROJEKT = {
    "Guld": ("GC=F", ["FRED:DFII10", "DX-Y.NYB", "^VIX"]),
    "Silver": ("SI=F", ["GC=F", "HG=F", "DX-Y.NYB"]),
    "Bitcoin": ("BTC-USD", ["^IXIC", "DX-Y.NYB", "FRED:WALCL"]),
    "Amazon": ("AMZN", ["^IXIC", "^TNX", "XLY"]),
    "Volvo": ("VOLV-B.ST", ["HG=F/GC=F", "XLI", "SEK=X"]),
    "Boliden": ("BOL.ST", ["HG=F", "GC=F", "SEK=X"]),
    "Vår Energi": ("VAR.OL", ["BZ=F", "NG=F", "NOK=X"]),
}

# ---------- Programmets egna förslag ----------

SEKTOR = {
    "Energy": [("BZ=F", "oljepriset styr intäkterna"), ("NG=F", "gaspriset"), ("XLE", "energisektorn i stort")],
    "Basic Materials": [("HG=F", "koppar – den viktigaste industrimetallen"), ("GC=F", "guld"), ("XME", "gruvbolag globalt"),
                        ("HG=F/GC=F", "koppar/guld mäter konjunkturen")],
    "Technology": [("^IXIC", "teknikbörsen"), ("SMH", "halvledarcykeln"), ("^TNX", "räntan påverkar värderingen av framtida vinster")],
    "Communication Services": [("^IXIC", "teknikbörsen"), ("^TNX", "räntan påverkar tillväxtbolag")],
    "Consumer Cyclical": [("XLY", "sällanköpssektorn"), ("^TNX", "räntan påverkar hushållens köpkraft"),
                          ("HYG", "kreditrisk – stiger när konjunkturen oroar")],
    "Consumer Defensive": [("XLP", "dagligvarusektorn"), ("^TNX", "defensiva aktier beter sig ofta som obligationer")],
    "Financial Services": [("XLF", "finanssektorn"), ("FRED:T10Y2Y", "räntekurvan styr bankernas räntenetto"),
                           ("^TNX", "räntenivån")],
    "Industrials": [("XLI", "industrisektorn"), ("HG=F/GC=F", "koppar/guld mäter konjunkturen"), ("HG=F", "koppar följer industrin")],
    "Healthcare": [("XLV", "hälsovårdssektorn"), ("^TNX", "räntan")],
    "Real Estate": [("^TNX", "räntan är fastighetsbolagens största kostnad"), ("XLRE", "fastighetssektorn"),
                    ("FRED:DFII10", "realräntan")],
    "Utilities": [("XLU", "kraftsektorn"), ("^TNX", "räntan"), ("NG=F", "gaspriset påverkar elpriset")],
}
LAND = {
    "Sweden": [("^OMX", "Stockholmsbörsen"), ("SEK=X", "kronan – många svenska bolag säljer i dollar"), ("EURSEK=X", "euron mot kronan")],
    "Norway": [("NOK=X", "norska kronan"), ("BZ=F", "Norges ekonomi följer oljan")],
    "Denmark": [("DKK=X", "danska kronan"), ("^STOXX50E", "Europabörsen")],
    "Finland": [("EURUSD=X", "euron"), ("^STOXX50E", "Europabörsen")],
    "Germany": [("^GDAXI", "DAX"), ("EURUSD=X", "euron")],
    "United States": [("^GSPC", "amerikanska börsen"), ("^TNX", "räntan")],
}
ALLTID = [("^GSPC", "världsbörsen – det mesta följer den"), ("DX-Y.NYB", "dollarn"), ("^VIX", "oro på marknaden"),
          ("^TNX", "räntan")]


def regelforslag(ticker: str, info: dict | None, redan: list, max_antal: int = 8) -> list:
    """Förslag på variabler utifrån tillgångens typ, sektor och land. Returnerar [(kod, skäl)]."""
    info = info or {}
    t = (ticker or "").upper()
    ut = []
    if t.endswith("=F"):
        ut += [("DX-Y.NYB", "råvaror prissätts i dollar"), ("FRED:DFII10", "realräntan – kostnaden för att äga något utan ränta"),
               ("^VIX", "oro på marknaden"), ("HG=F/GC=F", "konjunkturen"), ("^GSPC", "riskaptiten")]
        if t in ("GC=F", "SI=F", "PL=F"):
            ut += [("TIP", "inflationsskyddade obligationer"), ("GC=F/SI=F", "guld/silver-kvoten")]
        if t in ("CL=F", "BZ=F", "NG=F"):
            ut += [("XLE", "energibolagen"), ("HG=F", "industrins efterfrågan")]
    elif t.endswith("-USD"):
        ut += [("^IXIC", "krypto följer ofta teknikaktier"), ("DX-Y.NYB", "dollarn"), ("FRED:WALCL", "likviditet från centralbanken"),
               ("GC=F", "jämförelse med guld"), ("HYG", "riskaptit")]
    elif t.startswith("^"):
        ut += [("^VIX", "oro på marknaden"), ("^TNX", "räntan"), ("DX-Y.NYB", "dollarn"), ("HYG", "kreditrisk"),
               ("FRED:T10Y2Y", "räntekurvan – ofta tidig konjunktursignal")]
    else:
        ut += SEKTOR.get(info.get("sector", ""), [])
        ut += LAND.get(info.get("country", ""), [])
        if t.endswith(".ST"):
            ut += LAND["Sweden"]
        elif t.endswith(".OL"):
            ut += LAND["Norway"]
        elif t.endswith(".CO"):
            ut += LAND["Denmark"]
        elif t.endswith(".HE"):
            ut += LAND["Finland"]
    ut += ALLTID
    sett, svar = set(redan) | {ticker}, []
    for kod, skal in ut:
        if kod not in sett:
            sett.add(kod)
            svar.append((kod, skal))
    return svar[:max_antal]


def namn(kod: str) -> str:
    return NAMN.get(kod, kod)


# ---------- Hämta data ----------

def _naiv(s: pd.Series) -> pd.Series:
    idx = pd.DatetimeIndex(s.index)
    s.index = (idx.tz_localize(None) if idx.tz is not None else idx).normalize()
    s = s[~s.index.duplicated(keep="last")].sort_index()
    return pd.to_numeric(s, errors="coerce").dropna()


def _fred(kod: str) -> pd.Series:
    df = pd.read_csv(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={kod}")
    datum = df.columns[0]
    s = pd.Series(pd.to_numeric(df[kod], errors="coerce").values, index=pd.to_datetime(df[datum]))
    return _naiv(s)


def _yahoo(kod: str) -> pd.Series:
    import yfinance as yf
    h = yf.Ticker(kod).history(period="max", auto_adjust=True)
    if h is None or h.empty:
        return pd.Series(dtype=float)
    return _naiv(h["Close"].copy())


def hamta_serie(kod: str) -> pd.Series:
    """Daglig serie för en Yahoo-ticker, en FRED-serie (FRED:KOD) eller en kvot (A/B)."""
    kod = kod.strip()
    try:
        if "/" in kod:
            a, b = kod.split("/", 1)
            sa, sb = hamta_serie(a), hamta_serie(b)
            df = pd.concat([sa, sb], axis=1, join="inner").dropna()
            df = df[df.iloc[:, 1] != 0]
            return df.iloc[:, 0] / df.iloc[:, 1]
        if kod.upper().startswith("FRED:"):
            return _fred(kod.split(":", 1)[1].strip().upper())
        return _yahoo(kod)
    except Exception:
        return pd.Series(dtype=float)


# ---------- Statistik ----------

def _betacf(a, b, x):
    """Kedjebråk för den ofullständiga betafunktionen (Numerical Recipes)."""
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
    h = d
    for m in range(1, 300):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1.0 + aa / c if abs(c) > 1e-300 else 1e300
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1.0 + aa / c if abs(c) > 1e-300 else 1e300
        de = d * c
        h *= de
        if abs(de - 1.0) < 3e-12:
            break
    return h


def _betai(a, b, x):
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    lb = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x)
    if x < (a + 1) / (a + b + 2):
        return math.exp(lb) * _betacf(a, b, x) / a
    return 1.0 - math.exp(lb) * _betacf(b, a, 1 - x) / b


def f_pvarde(f, d1, d2):
    """P-värde för ett F-test."""
    if f is None or not np.isfinite(f) or f <= 0 or d2 <= 0:
        return 1.0
    return float(_betai(d2 / 2.0, d1 / 2.0, d2 / (d2 + d1 * f)))


def _rss(X, y):
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    e = y - X @ beta
    return float(e @ e)


def granger(y: pd.Series, x: pd.Series, p: int):
    """Hjälper x:s historik till att förutsäga y utöver y:s egen historik? Returnerar (F, p-värde)."""
    df = pd.concat({"y": y, "x": x}, axis=1).dropna()
    for i in range(1, p + 1):
        df[f"y{i}"] = df["y"].shift(i)
        df[f"x{i}"] = df["x"].shift(i)
    df = df.dropna()
    n = len(df)
    if n < 4 * p + 20:
        return None, None
    Y = df["y"].values
    ett = np.ones((n, 1))
    Xr = np.hstack([ett, df[[f"y{i}" for i in range(1, p + 1)]].values])
    Xu = np.hstack([Xr, df[[f"x{i}" for i in range(1, p + 1)]].values])
    rr, ru = _rss(Xr, Y), _rss(Xu, Y)
    d2 = n - 2 * p - 1
    if ru <= 0 or d2 <= 0:
        return None, None
    f = ((rr - ru) / p) / (ru / d2)
    return float(f), f_pvarde(f, p, d2)


def _korr(a: pd.Series, b: pd.Series):
    df = pd.concat([a, b], axis=1).dropna()
    if len(df) < 20 or df.iloc[:, 0].std() == 0 or df.iloc[:, 1].std() == 0:
        return None
    return float(df.iloc[:, 0].corr(df.iloc[:, 1]))


def forandring(s: pd.Series, kod: str) -> pd.Series:
    """Ränteserier: förändring i procentenheter. Övriga: logaritmisk avkastning."""
    if kod in RANTOR or (kod.upper().startswith("FRED:") and kod.upper() not in ("FRED:WALCL", "FRED:M2SL")):
        return s.diff()
    s = s[s > 0]
    return np.log(s).diff()


def _prognos_oos(y: np.ndarray, x: np.ndarray, start: int):
    """Expanderande fönster: för varje t ≥ start skattas y = a + b·x på allt före t och y[t] förutsägs.
    Jämförs med att bara gissa historiskt snitt (Campbell & Thompson 2008)."""
    sx, sy, sxx, sxy = np.cumsum(x), np.cumsum(y), np.cumsum(x * x), np.cumsum(x * y)
    pred, bas, utfall = [], [], []
    for t in range(start, len(y)):
        n = t
        mx, my = sx[t - 1] / n, sy[t - 1] / n
        var = sxx[t - 1] / n - mx * mx
        b = (sxy[t - 1] / n - mx * my) / var if var > 1e-18 else 0.0
        pred.append(my + b * (x[t] - mx))
        bas.append(my)
        utfall.append(y[t])
    pred, bas, utfall = np.array(pred), np.array(bas), np.array(utfall)
    sse_m, sse_b = float(((utfall - pred) ** 2).sum()), float(((utfall - bas) ** 2).sum())
    r2 = 1 - sse_m / sse_b if sse_b > 0 else None
    traff = float((np.sign(pred) == np.sign(utfall)).mean()) if len(utfall) else None
    traff_bas = float((np.sign(bas) == np.sign(utfall)).mean()) if len(utfall) else None
    # Enkel regel: äg när prognosen är positiv, annars kassa
    regel = float(utfall[pred > 0].sum()) if len(utfall) else None
    kop_behall = float(utfall.sum()) if len(utfall) else None
    return {"r2": r2, "traff": traff, "traff_bas": traff_bas, "regel": regel, "kop_behall": kop_behall, "n": len(utfall)}


# ---------- Huvudanalysen ----------

def forbered(y_pris: pd.Series, x_pris: pd.Series, kod_y: str, kod_x: str, frekvens: str, ar: int):
    """Linjerar två serier i tid och räknar förändringar. Veckodata (fredag) minskar problemet med olika stängningstider."""
    slut = y_pris.index.max()
    start = slut - pd.Timedelta(days=int(365.25 * ar) + 30)
    y, x = y_pris[y_pris.index >= start], x_pris[x_pris.index >= start - pd.Timedelta(days=30)]
    if frekvens == "W":
        y, x = y.resample("W-FRI").last(), x.resample("W-FRI").last().ffill(limit=2)
    else:
        x = x.reindex(x.index.union(y.index)).ffill(limit=5).reindex(y.index)
    df = pd.concat({"y": forandring(y.dropna(), kod_y), "x": forandring(x.dropna(), kod_x)}, axis=1).dropna()
    df = df[np.isfinite(df).all(axis=1)]
    return df


def analysera_variabel(df: pd.DataFrame, max_lag: int, fonster: int, regim: pd.Series | None = None, dev_andel=0.7):
    n = len(df)
    ut = {"n": n, "ok": n >= 60}
    if not ut["ok"]:
        return ut
    y, x = df["y"], df["x"]
    k0 = _korr(y, x)
    ut["korr"] = k0
    ut["r2"] = k0 * k0 if k0 is not None else None
    ut["beta"] = float(np.cov(x, y)[0, 1] / x.var()) if x.var() > 0 else None
    # Ledtider: x leder (k > 0) och y leder (k < 0)
    ut["ledtider"] = [(k, _korr(y, x.shift(k))) for k in range(1, max_lag + 1)]
    ut["eftersl"] = [(-k, _korr(y.shift(k), x)) for k in range(1, max_lag + 1)]
    # Dela tiden: utvecklingsperiod och testperiod
    s = int(n * dev_andel)
    dev, test = df.iloc[:s], df.iloc[s:]
    ut["delning"] = df.index[s]
    lag_dev = [(k, _korr(dev["y"], dev["x"].shift(k))) for k in range(1, max_lag + 1)]
    lag_dev = [(k, c) for k, c in lag_dev if c is not None]
    k_bast, c_bast = max(lag_dev, key=lambda kc: abs(kc[1])) if lag_dev else (1, None)
    ut["lag"], ut["lag_korr_dev"] = k_bast, c_bast
    ut["lag_korr_test"] = _korr(test["y"], test["x"].shift(k_bast)) if len(test) > 30 else None
    p = min(4, max_lag)
    ut["granger_f"], ut["granger_p"] = granger(dev["y"], dev["x"], p)
    ut["granger_p_alla"] = granger(y, x, p)[1]
    # Prognos utanför urvalet med ledtiden som valdes i utvecklingsperioden
    xs = x.shift(k_bast)
    d2 = pd.concat({"y": y, "x": xs}, axis=1).dropna()
    start = int(len(d2) * dev_andel)
    ut["oos"] = _prognos_oos(d2["y"].values, d2["x"].values, start) if len(d2) - start > 20 else {}
    # Förändras sambandet över tid?
    ut["korr_dev"], ut["korr_test"] = _korr(dev["y"], dev["x"]), _korr(test["y"], test["x"])
    rull = y.rolling(fonster).corr(x).dropna()
    ut["rullande"] = rull
    if len(rull) and k0:
        ut["samma_tecken"] = float((np.sign(rull) == np.sign(k0)).mean())
        ut["rull_min"], ut["rull_max"] = float(rull.min()), float(rull.max())
    # Lugn eller orolig marknad
    if regim is not None and len(regim):
        r = regim.reindex(df.index, method="ffill")
        med = r.median()
        hog, lag = df[r > med], df[r <= med]
        ut["korr_oro"], ut["korr_lugn"] = _korr(hog["y"], hog["x"]), _korr(lag["y"], lag["x"])
    return ut


def klassa(r: dict, n_var: int) -> tuple:
    """Placera variabeln i en klass. Gränsen för Granger skärps med antalet variabler (Bonferroni)."""
    if not r.get("ok"):
        return "För lite data", 0
    oos = (r.get("oos") or {}).get("r2")
    gp = r.get("granger_p")
    grans = 0.05 / max(n_var, 1)
    samma = (r.get("lag_korr_dev") or 0) * (r.get("lag_korr_test") or 0) > 0
    if oos is not None and oos > 0 and gp is not None and gp < grans and samma:
        return "Ledande", 4
    if (oos is not None and oos > 0 and samma and gp is not None and gp < 0.10) or (gp is not None and gp < grans):
        return "Möjligen ledande", 3
    if r.get("korr") is not None and abs(r["korr"]) >= 0.3:
        return "Samtidig", 2
    if r.get("korr") is not None and abs(r["korr"]) >= 0.15:
        return "Svag samtidig", 1
    return "Inget samband", 0


def kor(y_pris: pd.Series, kod_y: str, x_priser: dict, frekvens: str = "W", ar: int = 10, max_lag: int | None = None,
        regim: pd.Series | None = None) -> dict:
    """Analyserar alla variabler mot tillgången. x_priser = {kod: daglig serie}."""
    max_lag = max_lag or (12 if frekvens == "W" else 20)
    fonster = 52 if frekvens == "W" else 250
    if regim is not None and frekvens == "W":
        regim = regim.resample("W-FRI").last()
    res = {}
    for kod, s in x_priser.items():
        if s is None or len(s) < 100:
            res[kod] = {"ok": False, "n": 0}
            continue
        df = forbered(y_pris, s, kod_y, kod, frekvens, ar)
        res[kod] = analysera_variabel(df, max_lag, fonster, regim)
    for kod, r in res.items():
        r["klass"], r["poang"] = klassa(r, len(res))
    return {"res": res, "frekvens": frekvens, "max_lag": max_lag, "fonster": fonster, "ar": ar,
            "tester": len(res) * (2 * max_lag + 2)}


def tabell(utfall: dict) -> pd.DataFrame:
    enhet = "v" if utfall["frekvens"] == "W" else "d"
    rader = []
    for kod, r in utfall["res"].items():
        oos = r.get("oos") or {}
        rader.append({
            "kod": kod, "Variabel": namn(kod), "Klass": r.get("klass"), "_poang": r.get("poang", 0),
            "Samband samma period": r.get("korr"), "Förklarar (R²)": r.get("r2"),
            "Bästa ledtid": f"{r['lag']} {enhet}" if r.get("ok") else "–",
            "Ledande korr. utv.": r.get("lag_korr_dev"), "Ledande korr. test": r.get("lag_korr_test"),
            "Granger p (utv.)": r.get("granger_p"), "Prognos R² test": oos.get("r2"),
            "Rätt riktning test": oos.get("traff"),
            "Korr. utv.": r.get("korr_dev"), "Korr. test": r.get("korr_test"),
            "Korr. oro": r.get("korr_oro"), "Korr. lugn": r.get("korr_lugn"), "n": r.get("n", 0),
        })
    df = pd.DataFrame(rader)
    if df.empty:
        return df
    df["_abs"] = df["Samband samma period"].abs().fillna(0)
    return df.sort_values(["_poang", "_abs"], ascending=False).reset_index(drop=True)


# ---------- Automatisk sökning ----------

def snabbrangordning(y_pris: pd.Series, kod_y: str, x_priser: dict, frekvens="W", ar=10) -> pd.DataFrame:
    """Snabb rangordning av många kandidater: samtidig korrelation och prognos utanför urvalet."""
    utfall = kor(y_pris, kod_y, x_priser, frekvens, ar)
    df = tabell(utfall)
    return df[df["Klass"] != "För lite data"] if not df.empty else df


# ---------- Slutsats och analys ----------

def _p(x, dec=2):
    return "–" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.{dec}f}".replace(".", ",").replace("-", "−")


def slutsats(utfall: dict, namn_y: str) -> dict:
    df = tabell(utfall)
    df = df[df["Klass"] != "För lite data"]
    enhet = "veckor" if utfall["frekvens"] == "W" else "dagar"
    if df.empty:
        return {"dom": "Ingen data", "farg": "gul", "rubrik": "Det gick inte att räkna",
                "ingress": "Ingen av variablerna hade tillräckligt med data för perioden.",
                "varfor": ["Kontrollera tickrarna, eller välj en kortare period."], "palitlighet": [], "inte": [], "gora": []}
    led = df[df["Klass"] == "Ledande"]
    mojl = df[df["Klass"] == "Möjligen ledande"]
    sam = df[df["Klass"].isin(["Samtidig", "Ledande", "Möjligen ledande"]) & (df["Samband samma period"].abs() >= 0.3)]
    bast = df.iloc[0]
    storst = df.loc[df["_abs"].idxmax()]
    if len(led):
        dom, farg = "Ledande samband hittat", "gron"
        rubrik = f"{led.iloc[0]['Variabel']} har tenderat att föregå {namn_y} – även i testperioden"
        ingress = (f"Variabeln förbättrade prognosen på data som inte användes när modellen togs fram "
                   f"(prognos-R² {_p(led.iloc[0]['Prognos R² test'], 3)}). Effekten är sannolikt liten – testa den som ett filter, inte som en ensam signal.")
    elif len(mojl):
        dom, farg = "Svaga tecken på ledning", "gul"
        rubrik = f"{mojl.iloc[0]['Variabel']} kan ha ett visst försprång – men beviset är svagt"
        ingress = ("Variabeln klarade bara ett av de två proven (prognos på testdata och Granger-test med skärpt gräns). "
                   "Det räcker inte för att handla på. Följ upp om ett år med ny data.")
    elif len(sam):
        dom, farg = "Samband – men ingen förvarning", "gul"
        rubrik = f"{storst['Variabel']} rör sig med {namn_y} – men säger inget om vad som händer härnäst"
        ingress = (f"Korrelationen samma period är {_p(storst['Samband samma period'])}: den förklarar ungefär "
                   f"{_p(storst['Förklarar (R²)'] * 100, 0)} % av rörelserna. Men ingen variabel förbättrade prognosen på testdata. "
                   "Användbart för att förstå risken – inte för att tajma köp.")
    else:
        dom, farg = "Inga tydliga samband", "rod"
        rubrik = f"Ingen av variablerna förklarar {namn_y} särskilt väl"
        ingress = "Alla samband är svaga. Prova andra variabler – klicka på ”Sök bland kandidaterna” för att låta programmet leta."
    varfor = [f"Starkast samband samma period: **{storst['Variabel']}** (korrelation {_p(storst['Samband samma period'])}). "
              "Positiv = rör sig åt samma håll, negativ = åt motsatt håll."]
    for _, r in df.head(5).iterrows():
        if r["Klass"] in ("Ledande", "Möjligen ledande"):
            varfor.append(f"**{r['Variabel']}**: bästa ledtid {r['Bästa ledtid']}, korrelation {_p(r['Ledande korr. utv.'])} i "
                          f"utvecklingsperioden och {_p(r['Ledande korr. test'])} i testperioden. Granger p = {_p(r['Granger p (utv.)'], 3)}.")
    for _, r in df.iterrows():
        a, b = r["Korr. utv."], r["Korr. test"]
        if a is not None and b is not None and abs(a - b) >= 0.25:
            varfor.append(f"Sambandet med **{r['Variabel']}** har förändrats: {_p(a)} tidigare mot {_p(b)} senaste perioden.")
        o, l = r["Korr. oro"], r["Korr. lugn"]
        if o is not None and l is not None and abs(o - l) >= 0.2:
            varfor.append(f"**{r['Variabel']}** beter sig olika i oroliga ({_p(o)}) och lugna ({_p(l)}) marknader.")
    n = int(df["n"].median())
    pal = []
    pal.append(("bra" if n >= 250 else "varning" if n < 120 else "neutral",
                f"Cirka {n} observationer per variabel ({enhet}). " + ("Det är bra." if n >= 250 else "Det är ganska få – resultaten är osäkra.")))
    pal.append(("varning", f"Ungefär {utfall['tester']} tester gjordes ({len(df)} variabler × ledtider åt båda hållen). "
                "Några ser signifikanta ut av ren slump – därför skärps gränsen för Granger-testet till "
                f"{_p(0.05 / max(len(df), 1), 3)} och prognosen måste klara testperioden."))
    if utfall["frekvens"] == "D":
        pal.append(("varning", "Dagsdata: marknader stänger vid olika tider (USA efter Stockholm, krypto även på helger). "
                    "En ledtid på 1 dag kan bero på klockan. Kontrollera med veckodata."))
    else:
        pal.append(("bra", "Veckodata minskar problemet med olika stängningstider."))
    inte = ["Korrelation betyder inte orsak – två saker kan drivas av en tredje (t.ex. räntan).",
            "Ett samband samma period går inte att handla på: när du ser variabeln röra sig har aktien redan gjort det.",
            "Prognos-R² mäter bara linjära samband och tar inte hänsyn till courtage.",
            "Historiska samband kan försvinna när många upptäcker dem (McLean & Pontiff 2016)."]
    gora = []
    if len(led) or len(mojl):
        v = (led if len(led) else mojl).iloc[0]["Variabel"]
        gora.append(f"Använd {v} som ett extra villkor i köpchecklistan eller screeningen – inte som ensam köpsignal.")
        gora.append("Kör analysen igen om 6–12 månader. Håller sambandet på ny data är det mer trovärdigt.")
    if len(sam):
        gora.append(f"Använd {storst['Variabel']} för att förstå risken: rör den sig kraftigt kommer {namn_y} sannolikt också att göra det.")
    gora.append("Låt programmet söka bland kandidaterna och lägg till de mest lovande – men räkna med att fler tester ger fler slumpträffar.")
    gora.append("Byt till dagsdata eller en annan period och se om resultatet står sig.")
    return {"dom": dom, "farg": farg, "rubrik": rubrik, "ingress": ingress, "varfor": varfor, "palitlighet": pal,
            "inte": inte, "gora": gora}
