"""Handelsstrategier med fasta regler. Varje strategi räknar signaler, köpkandidater och ett historiskt test.

Första strategin: Rekylfångaren – köper tillfälliga nedgångar i aktier med positiv trend och säljer när kursen
studsat tillbaka i sitt åttadagarsintervall (egen tolkning utifrån guiden i ProInvesting, modell 1.3).
"""
import numpy as np
import pandas as pd

# ---------- Strategibeskrivningar ----------

STRATEGIER = {
    "Rekylfångaren": {
        "ikon": "🎯",
        "kort": "Köper tillfälliga nedgångar i aktier med positiv trend och säljer när kursen har studsat tillbaka.",
        "ide": ("Aktien ska vara i upptrend, och börsen också. När kursen stänger nära botten av sitt intervall "
                "för de senaste 8 börsdagarna köper vi. När den stänger nära toppen av intervallet säljer vi. "
                "Högst 8 innehav på 12,5 % vardera. Inget fast vinstmål och ingen tidsgräns – bara signal eller stop loss."),
        "regler": [
            ("Sälj först", "Sälj ett innehav vid en ny säljsignal (läge ≥ 95) eller när stängningskursen är högst 70 % av "
                           "köppriset (dagsmodellen) eller 85 % (veckomodellen). Annars behåll."),
            ("Räkna lediga platser", "8 minus antalet innehav som ligger kvar. Har du 8 kvar köper du inget."),
            ("Kolla börsen", "Nya köp bara när börsindexet är i positiv trend (stängning över MA 100). "
                             "Vid negativ börstrend gäller säljreglerna som vanligt, men inga nya köp."),
            ("Hitta köpsignaler", "Ny köpsignal i dag (läge under 4,5), aktien i positiv trend (över MA 100) och kurs minst 1 kr."),
            ("Prioritera de största fallen", "Fler kandidater än platser? Ta dem som fallit mest de senaste 5 dagarna (lägst 5d ROC)."),
            ("Lägg order till nästa öppning", "1/8 av strategins kapital (12,5 %) per nytt innehav. Resten i kassan, ingen belåning. "
                                              "Skriv upp verkligt köppris och stoppnivå."),
        ],
        "formel": "Läge = 100 × (dagens stängning − lägsta stängning) / (högsta stängning − lägsta stängning), "
                  "räknat på dagens och de 7 föregående börsdagarnas stängningar.",
        "forskning": [
            "Kortsiktig reversal: aktier som fallit mycket på kort sikt tenderar att återhämta sig de närmaste dagarna och "
            "veckorna (Lehmann 1990, Jegadeesh 1990; Nagel 2012 visar att effekten är störst när volatiliteten är hög).",
            "Trendfilter: att bara köpa när kursen ligger över ett långt glidande medelvärde har historiskt minskat de stora "
            "nedgångarna (Faber 2007; Moskowitz, Ooi & Pedersen 2012 om tidsseriemomentum).",
            "Kombinationen – köp svackor i en stigande trend – är en klassisk swingmetod (t.ex. Connors & Alvarez, RSI 2). "
            "Den ger många små vinster och färre men större förluster, så stoppen och positionsstorleken är viktiga.",
            "Courtage och spread äter mycket i en strategi med 100–160 affärer per år. Testa alltid med avgifter.",
        ],
        "original": ("Guidens referens (NeuroQuants egen simulering 2005–2026, ej oberoende granskad): dagsmodell 17,0 % per år, "
                     "största nedgång −23,5 %, 67 % vinstaffärer, 13 dagars snittinnehav. Veckomodell 11,2 % per år, −22,3 %. "
                     "Plattformens trend är en egen beräkning – här används kurs över MA 100, som stämde i 30 av 33 kontrollerade fall."),
        "versioner": {"Daglig": {"stop": 0.70, "text": "Kontrollera efter varje börsstängning · stop 30 % under köppris"},
                      "Veckovis": {"stop": 0.85, "text": "Kontrollera efter fredagens stängning · stop 15 % under köppris"}},
        "platser": 8, "kop": 4.5, "salj": 95.0, "fonster": 8, "trend_ma": 100, "roc": 5, "minpris": 1.0,
    },
}
COURTAGE = 0.0005


# ---------- Grundberäkningar ----------

def _rensa(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    idx = pd.DatetimeIndex(df.index)
    df.index = (idx.tz_localize(None) if idx.tz is not None else idx).normalize()
    df = df[~df.index.duplicated(keep="last")].sort_index()
    return df.dropna(subset=["Close"])


def veckodata(df: pd.DataFrame) -> pd.DataFrame:
    """Veckostaplar som slutar på fredagen (sista handelsdagen i veckan)."""
    df = _rensa(df)
    if "Open" not in df:
        df["Open"] = df["Close"]
    v = df.resample("W-FRI").agg({"Open": "first", "Close": "last"}).dropna(subset=["Close"])
    # Datumet sätts till veckans sista faktiska handelsdag
    sista = df["Close"].groupby(pd.Grouper(freq="W-FRI")).apply(lambda s: s.index[-1] if len(s) else pd.NaT).dropna()
    v.index = pd.DatetimeIndex(sista.reindex(v.index).values)
    return v


def lage(close: pd.Series, fonster: int = 8) -> pd.Series:
    """Var stängningen ligger mellan lägsta (0) och högsta (100) stängning de senaste `fonster` börsdagarna."""
    lo = close.rolling(fonster, min_periods=fonster).min()
    hi = close.rolling(fonster, min_periods=fonster).max()
    spann = (hi - lo).where(hi > lo)
    return 100 * (close - lo) / spann


def markeringar(lg: pd.Series, kop: float = 4.5, salj: float = 95.0) -> pd.Series:
    """Nya signaler: 'köp' under kop och 'sälj' från salj. Samma signal två gånger i rad räknas inte som ny."""
    ut = pd.Series(index=lg.index, dtype=object)
    senast = None
    for t, v in lg.items():
        if pd.isna(v):
            continue
        if v < kop and senast != "köp":
            ut[t] = senast = "köp"
        elif v >= salj and senast != "sälj":
            ut[t] = senast = "sälj"
    return ut


def trend_serie(close: pd.Series, n: int = 100) -> pd.Series:
    return close > close.rolling(n, min_periods=n).mean()


def index_trend(index_close: pd.Series | None, n: int = 100, version: str = "Daglig") -> dict | None:
    if index_close is None or len(index_close) < n + 5:
        return None
    c = index_close.copy()
    idx = pd.DatetimeIndex(c.index)
    c.index = (idx.tz_localize(None) if idx.tz is not None else idx).normalize()
    c = c[~c.index.duplicated(keep="last")].sort_index().dropna()
    if version == "Veckovis":
        c = veckodata(pd.DataFrame({"Close": c}))["Close"]
        if len(c) < n + 5:
            return None
    ma = c.rolling(n).mean()
    pos = bool(c.iloc[-1] > ma.iloc[-1])
    return {"positiv": pos, "pris": float(c.iloc[-1]), "ma": float(ma.iloc[-1]), "avst": float(c.iloc[-1] / ma.iloc[-1] - 1),
            "datum": c.index[-1], "serie": c}


def forbered(df: pd.DataFrame, version: str = "Daglig", namn: str = "Rekylfångaren") -> pd.DataFrame | None:
    """Alla dagliga (eller veckovisa) värden strategin behöver för en aktie."""
    S = STRATEGIER[namn]
    if df is None or len(df) < S["trend_ma"] + 10:
        return None
    df = _rensa(df)
    if "Open" not in df:
        df["Open"] = df["Close"]
    if version == "Veckovis":
        df = veckodata(df)
        if len(df) < S["trend_ma"] + 10:
            return None
    c = df["Close"]
    ut = pd.DataFrame({"open": df["Open"].fillna(c), "close": c})
    ut["lage"] = lage(c, S["fonster"])
    ut["signal"] = markeringar(ut["lage"], S["kop"], S["salj"])
    ut["trend"] = trend_serie(c, S["trend_ma"])
    ut["ma"] = c.rolling(S["trend_ma"]).mean()
    ut["roc"] = 100 * (c / c.shift(S["roc"]) - 1)
    return ut


def analysera(df: pd.DataFrame, version: str = "Daglig", namn: str = "Rekylfångaren") -> dict | None:
    """Läget i dag för en aktie."""
    S = STRATEGIER[namn]
    f = forbered(df, version, namn)
    if f is None or f["lage"].dropna().empty:
        return None
    sista = f.iloc[-1]
    sig = f["signal"].dropna()
    senaste = (sig.iloc[-1], sig.index[-1], float(f.loc[sig.index[-1], "lage"])) if len(sig) else (None, None, None)
    ny_idag = f["signal"].iloc[-1] if isinstance(f["signal"].iloc[-1], str) else None
    pris = float(sista["close"])
    lg = None if pd.isna(sista["lage"]) else float(sista["lage"])
    trend = bool(sista["trend"])
    kop_idag = ny_idag == "köp"
    return {"pris": pris, "lage": lg, "trend": trend, "ma": None if pd.isna(sista["ma"]) else float(sista["ma"]),
            "roc": None if pd.isna(sista["roc"]) else float(sista["roc"]),
            "senaste_signal": senaste[0], "senaste_datum": senaste[1], "senaste_lage": senaste[2],
            "ny_idag": ny_idag, "kop_ok": kop_idag and trend and pris >= S["minpris"],
            "dagar_sedan": int((f.index > senaste[1]).sum()) if senaste[1] is not None else None,
            "datum": f.index[-1], "serie": f}


def innehav_status(df: pd.DataFrame, kopkurs: float, version: str = "Daglig", namn: str = "Rekylfångaren",
                   kopdatum=None) -> dict | None:
    """Sälj eller behåll för ett innehav enligt reglerna."""
    a = analysera(df, version, namn)
    if a is None:
        return None
    stopfaktor = STRATEGIER[namn]["versioner"][version]["stop"]
    stopniva = kopkurs * stopfaktor
    salj_signal = a["senaste_signal"] == "sälj"
    if kopdatum is not None and a["senaste_datum"] is not None and salj_signal:
        salj_signal = pd.Timestamp(a["senaste_datum"]) >= pd.Timestamp(kopdatum)
    stop = a["pris"] <= stopniva
    if stop:
        beslut, orsak = "Sälj", f"Stop loss nådd ({stopfaktor * 100:.0f} % av köppriset)"
    elif salj_signal:
        beslut, orsak = "Sälj", f"Säljsignal {pd.Timestamp(a['senaste_datum']):%Y-%m-%d} (läge {a['senaste_lage']:.1f})"
    else:
        beslut, orsak = "Behåll", "Ingen säljsignal och stoppen är inte nådd"
    a.update({"kopkurs": kopkurs, "stopniva": stopniva, "beslut": beslut, "orsak": orsak, "avk": a["pris"] / kopkurs - 1})
    return a


def orderstorlek(kapital: float, kurs: float, platser: int = 8, courtage: float = COURTAGE) -> tuple:
    belopp = kapital / platser
    antal = int(belopp // (kurs * (1 + courtage))) if kurs > 0 else 0
    return belopp, antal, antal * kurs * (1 + courtage)


# ---------- Historiskt test ----------

def affarer_en_aktie(df: pd.DataFrame, version: str = "Daglig", namn: str = "Rekylfångaren", index_close=None) -> pd.DataFrame:
    """Varje köp→sälj i en enskild aktie (utan platsbegränsning). Köp och sälj sker på nästa öppning."""
    S = STRATEGIER[namn]
    f = forbered(df, version, namn)
    if f is None:
        return pd.DataFrame()
    stopf = S["versioner"][version]["stop"]
    gate = None
    if index_close is not None:
        it = index_trend(index_close, S["trend_ma"], version)
        if it is not None:
            s = it["serie"]
            gate = (s > s.rolling(S["trend_ma"]).mean()).reindex(f.index, method="ffill")
    rader, inne, k_t, k_p = [], False, None, None
    idx = f.index
    for i in range(len(idx) - 1):
        r = f.iloc[i]
        if inne:
            if r["signal"] == "sälj" or r["close"] <= k_p * stopf:
                ut_p = f["open"].iloc[i + 1]
                rader.append({"Köpt": k_t, "Sålt": idx[i + 1], "Köpkurs": k_p, "Säljkurs": ut_p,
                              "Avkastning": (ut_p * (1 - COURTAGE)) / (k_p * (1 + COURTAGE)) - 1,
                              "Dagar": int(i + 1 - idx.get_loc(k_t)), "Orsak": "Säljsignal" if r["signal"] == "sälj" else "Stop loss"})
                inne = False
        elif r["signal"] == "köp" and r["trend"] and r["close"] >= S["minpris"] and (gate is None or bool(gate.iloc[i])):
            k_t, k_p, inne = idx[i + 1], f["open"].iloc[i + 1], True
    return pd.DataFrame(rader)


def backtest(kurser: dict, index_close: pd.Series | None, version: str = "Daglig", namn: str = "Rekylfångaren",
             startkapital: float = 100_000, courtage: float = COURTAGE) -> dict | None:
    """Portföljtest med 8 platser på 1/8 vardera, köp och sälj på nästa öppning, sälj före köp."""
    S = STRATEGIER[namn]
    stopf, platser = S["versioner"][version]["stop"], S["platser"]
    data = {t: f for t, df in kurser.items() if (f := forbered(df, version, namn)) is not None}
    if not data:
        return None
    datum = sorted(set().union(*[set(f.index) for f in data.values()]))
    datum = pd.DatetimeIndex(datum)
    start = datum[0] + pd.Timedelta(days=200 if version == "Daglig" else 800)
    datum = datum[datum >= start]
    if len(datum) < 30:
        return None
    gate = pd.Series(True, index=datum)
    if index_close is not None:
        it = index_trend(index_close, S["trend_ma"], version)
        if it is not None:
            s = it["serie"]
            gate = (s > s.rolling(S["trend_ma"]).mean()).reindex(datum, method="ffill").fillna(False)
    F = {t: f.reindex(datum) for t, f in data.items()}
    T = list(F)
    O = np.column_stack([F[t]["open"].to_numpy(float) for t in T])
    C = pd.DataFrame({t: F[t]["close"] for t in T}).ffill().to_numpy(float)
    SIG = np.column_stack([F[t]["signal"].map({"köp": 1, "sälj": -1}).fillna(0).to_numpy(int) for t in T])
    TR = np.column_stack([F[t]["trend"].fillna(False).astype(bool).to_numpy() for t in T])
    ROC = np.column_stack([F[t]["roc"].to_numpy(float) for t in T])
    G = gate.to_numpy(bool)
    kassa, innehav, affarer, kurva = startkapital, {}, [], []
    salj_order, kop_order = [], []
    for i, d in enumerate(datum):
        # 1. Utför gårdagens order på dagens öppning
        for j in salj_order:
            h = innehav.pop(j)
            p = O[i, j] if not np.isnan(O[i, j]) else C[i, j]
            kassa += h["antal"] * p * (1 - courtage)
            affarer.append({"Aktie": T[j], "Köpt": h["datum"], "Sålt": d, "Köpkurs": h["pris"], "Säljkurs": p,
                            "Avkastning": (p * (1 - courtage)) / (h["pris"] * (1 + courtage)) - 1,
                            "Dagar": int(i - h["i"]), "Orsak": h["orsak"]})
        if kop_order:
            varde = kassa + sum(h["antal"] * C[i - 1, j] for j, h in innehav.items())
            for j in kop_order:
                p = O[i, j]
                if np.isnan(p) or p <= 0:
                    continue
                antal = int(min(varde / platser, kassa) // (p * (1 + courtage)))
                if antal <= 0:
                    continue
                kassa -= antal * p * (1 + courtage)
                innehav[j] = {"antal": antal, "pris": p, "datum": d, "i": i, "orsak": ""}
        salj_order, kop_order = [], []
        # 2. Efter stängning: sälj först
        for j, h in innehav.items():
            if SIG[i, j] == -1:
                h["orsak"] = "Säljsignal"
                salj_order.append(j)
            elif not np.isnan(C[i, j]) and C[i, j] <= h["pris"] * stopf:
                h["orsak"] = "Stop loss"
                salj_order.append(j)
        varde = kassa + sum(h["antal"] * C[i, j] for j, h in innehav.items())
        kurva.append(varde)
        # 3. Lediga platser och nya köp
        lediga = platser - (len(innehav) - len(salj_order))
        if lediga > 0 and G[i] and i < len(datum) - 1:
            ok = (SIG[i] == 1) & TR[i] & (C[i] >= S["minpris"])
            kand = [j for j in np.flatnonzero(ok) if j not in innehav]
            kand.sort(key=lambda j: ROC[i, j] if not np.isnan(ROC[i, j]) else 0)
            kop_order = kand[:lediga]
    kurva = pd.Series(kurva, index=datum)
    af = pd.DataFrame(affarer)
    ar = (datum[-1] - datum[0]).days / 365.25
    dd = float((kurva / kurva.cummax() - 1).min())
    ut = {"kurva": kurva, "affarer": af, "ar": ar, "cagr": (kurva.iloc[-1] / startkapital) ** (1 / ar) - 1 if ar > 0 else None,
          "total": kurva.iloc[-1] / startkapital - 1, "maxdd": dd, "n_aktier": len(data), "oppna": len(innehav),
          "start": datum[0], "slut": datum[-1]}
    if len(af):
        v, f_ = af[af["Avkastning"] > 0], af[af["Avkastning"] <= 0]
        ut.update({"vinstandel": len(v) / len(af), "per_ar": len(af) / ar if ar else None, "snittdagar": af["Dagar"].mean(),
                   "snittvinst": v["Avkastning"].mean() if len(v) else None, "snittforlust": f_["Avkastning"].mean() if len(f_) else None,
                   "stopp": int((af["Orsak"] == "Stop loss").sum())})
    if index_close is not None and len(index_close):
        ix = index_close.copy()
        ixi = pd.DatetimeIndex(ix.index)
        ix.index = (ixi.tz_localize(None) if ixi.tz is not None else ixi).normalize()
        ix = ix[~ix.index.duplicated(keep="last")].sort_index().reindex(datum, method="ffill").dropna()
        if len(ix):
            ut["index_kurva"] = ix / ix.iloc[0] * startkapital
            ut["index_total"] = float(ix.iloc[-1] / ix.iloc[0] - 1)
    return ut
