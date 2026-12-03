"""Backtest av regelboken.

Två tester, båda körda över många startdatum (ett per månad) och många aktier/index,
så att resultatet inte hänger på en enda lyckad period:

A. GAV-principen: köp i steg vid stödnivåer  –  jämfört med att köpa allt direkt.
B. Säkra vinst vid +30 %: sälj en andel varje gång kursen stigit 30 %  –  jämfört med att behålla allt.

Inga framtidsdata: stödnivåer räknas bara fram ur bottnar som var bekräftade före startdagen.
"""
import numpy as np
import pandas as pd

HANDELSDAGAR_PER_MAN = 21


# ---------- Stödnivåer ----------

def pivot_bottnar(df: pd.DataFrame, k: int = 10) -> pd.Series:
    """Lokala bottnar: dagens Low är lägst inom ±k dagar. Indexeras på dagen då botten blev bekräftad (k dagar senare)."""
    low = df["Low"]
    fonster = low.rolling(2 * k + 1, center=True).min()
    ar_botten = low == fonster
    bottnar = low[ar_botten]
    bekraftad = [df.index[min(df.index.get_loc(d) + k, len(df) - 1)] for d in bottnar.index]
    return pd.Series(bottnar.values, index=pd.DatetimeIndex(bekraftad)).sort_index()


def stodnivaer(bottnar: pd.Series, start: pd.Timestamp, pris: float, antal: int = 2,
               bakat_dagar: int = 365, min_avstand: float = 0.03):
    """Stöd under dagens kurs, närmast först, sammanslagna om de ligger inom 3 % från varandra."""
    kand = bottnar[(bottnar.index <= start) & (bottnar.index > start - pd.Timedelta(days=bakat_dagar))]
    kand = sorted([x for x in kand.values if x < pris * 0.98], reverse=True)
    niva = []
    for x in kand:
        if not niva or x < niva[-1] * (1 - min_avstand):
            niva.append(float(x))
        if len(niva) == antal:
            break
    return niva


# ---------- A. GAV-principen ----------

def gav_ett_fonster(df, i0, bottnar, vikter, kopfonster, horisont, courtage, reserv_niva=(0.05, 0.10)):
    """Ett startdatum. Returnerar dict med utfall för båda strategierna."""
    start = df.index[i0]
    pris0 = float(df["Close"].iloc[i0])
    slut_i = min(i0 + horisont, len(df) - 1)
    pris_slut = float(df["Close"].iloc[slut_i])
    kapital = 1.0

    # Allt direkt
    andelar_direkt = kapital * (1 - courtage) / pris0
    varde_direkt = andelar_direkt * pris_slut

    # I steg: första delen direkt, resten som köporder på stödnivåerna
    niva = stodnivaer(bottnar, start, pris0, antal=len(vikter) - 1)
    riktiga = len(niva)
    while len(niva) < len(vikter) - 1:  # reserv om historiken saknar stöd
        niva.append(pris0 * (1 - reserv_niva[min(len(niva), len(reserv_niva) - 1)]))
    andelar = kapital * vikter[0] * (1 - courtage) / pris0
    kassa = kapital * (1 - vikter[0])
    kopt = [pris0]
    fyllda = [True]
    sista_kop_i = min(i0 + kopfonster, slut_i)
    open_, low = df["Open"].values, df["Low"].values
    for v, n in zip(vikter[1:], niva):
        fylld = False
        for j in range(i0 + 1, sista_kop_i + 1):
            if low[j] <= n:
                pris = min(n, open_[j])  # öppnar kursen under nivån fylls ordern på öppningskursen
                andelar += kapital * v * (1 - courtage) / pris
                kassa -= kapital * v
                kopt.append(pris)
                fylld = True
                break
        fyllda.append(fylld)
    varde_steg = andelar * pris_slut + kassa
    investerat = kapital - kassa
    snittkurs = investerat * (1 - courtage) / andelar if andelar else None
    return {
        "start": start, "direkt": varde_direkt - 1, "steg": varde_steg - 1,
        "skillnad": varde_steg - varde_direkt, "snittkurs_mot_start": snittkurs / pris0 - 1 if snittkurs else None,
        "fylld_2": fyllda[1] if len(fyllda) > 1 else None, "fylld_3": fyllda[2] if len(fyllda) > 2 else None,
        "riktiga_stod": riktiga, "oinvesterat": kassa, "nivaer": niva, "kop": kopt,
    }


# ---------- B. Säkra vinst ----------

def sakra_ett_fonster(df, i0, troskel, andel, horisont, courtage):
    pris0 = float(df["Close"].iloc[i0])
    slut_i = min(i0 + horisont, len(df) - 1)
    close, high, open_ = df["Close"].values, df["High"].values, df["Open"].values
    andelar_h = (1 - courtage) / pris0
    andelar_s = andelar_h
    kassa = 0.0
    ref = pris0
    forsaljningar = []
    varden_h, varden_s = [], []
    for j in range(i0 + 1, slut_i + 1):
        mal = ref * (1 + troskel)
        if high[j] >= mal and andelar_s > 0:
            pris = max(mal, open_[j])  # öppnar kursen över målet säljs på öppningskursen
            salj = andelar_s * andel
            andelar_s -= salj
            kassa += salj * pris * (1 - courtage)
            forsaljningar.append((df.index[j], pris))
            ref = mal
        varden_h.append(andelar_h * close[j])
        varden_s.append(andelar_s * close[j] + kassa)

    def maxdd(v):
        v = np.array(v)
        return float((v / np.maximum.accumulate(v) - 1).min()) if len(v) else None

    return {
        "start": df.index[i0], "behall": varden_h[-1] - 1 if varden_h else None,
        "sakra": varden_s[-1] - 1 if varden_s else None,
        "skillnad": (varden_s[-1] - varden_h[-1]) if varden_h else None,
        "antal_salj": len(forsaljningar), "maxdd_behall": maxdd(varden_h), "maxdd_sakra": maxdd(varden_s),
        "forsaljningar": forsaljningar,
    }


# ---------- Körning över många startdatum ----------

def startpunkter(df, start_ar, horisont, steg=HANDELSDAGAR_PER_MAN):
    """Ett startdatum per månad, bara där hela horisonten finns i datan."""
    ok = np.where(df.index >= pd.Timestamp(f"{start_ar}-01-01"))[0]
    if not len(ok):
        return []
    return list(range(max(ok[0], 260), len(df) - horisont, steg))  # minst ett år historik för stödnivåer


def kor_gav(kurser: dict, start_ar, vikter, kopfonster_man, horisont_man, courtage, k=10):
    rader = []
    for ticker, df in kurser.items():
        if df is None or len(df) < 400:
            continue
        bottnar = pivot_bottnar(df, k)
        h = horisont_man * HANDELSDAGAR_PER_MAN
        for i0 in startpunkter(df, start_ar, h):
            r = gav_ett_fonster(df, i0, bottnar, vikter, kopfonster_man * HANDELSDAGAR_PER_MAN, h, courtage)
            r["ticker"] = ticker
            rader.append(r)
    return pd.DataFrame(rader)


def kor_sakra(kurser: dict, start_ar, troskel, andel, horisont_man, courtage):
    rader = []
    for ticker, df in kurser.items():
        if df is None or len(df) < 400:
            continue
        h = horisont_man * HANDELSDAGAR_PER_MAN
        for i0 in startpunkter(df, start_ar, h):
            r = sakra_ett_fonster(df, i0, troskel, andel, h, courtage)
            r["ticker"] = ticker
            rader.append(r)
    return pd.DataFrame(rader)


def dela_perioder(res: pd.DataFrame, andel_utv=0.7):
    """Markerar varje startdatum som utvecklingsperiod (första 70 %) eller testperiod (sista 30 %)."""
    if res.empty:
        return res
    grans = res["start"].min() + (res["start"].max() - res["start"].min()) * andel_utv
    res = res.copy()
    res["period"] = np.where(res["start"] <= grans, "Utvecklingsperiod", "Testperiod")
    return res


def sammanfatta(res: pd.DataFrame, kol_a, kol_b):
    """Andel fall där B slog A, medel- och medianskillnad, per period och totalt."""
    def en(g):
        return pd.Series({
            "Antal fönster": len(g),
            "Andel där regeln vann": float((g["skillnad"] > 0).mean()),
            "Medelskillnad": float(g["skillnad"].mean()),
            "Medianskillnad": float(g["skillnad"].median()),
            kol_a: float(g[kol_a].mean()), kol_b: float(g[kol_b].mean()),
        })
    if res.empty:
        return pd.DataFrame()
    delar = {"Hela perioden": en(res)}
    for p, g in res.groupby("period"):
        delar[p] = en(g)
    return pd.DataFrame(delar).T


# ---------- C. Händelsestudie: ny 100-dagars högsta efter lång tystnad ----------

OMXS30 = ["ABB.ST", "ADDT-B.ST", "ALFA.ST", "ASSA-B.ST", "AZN.ST", "ATCO-A.ST", "BOL.ST", "EPI-A.ST", "EQT.ST",
          "ERIC-B.ST", "ESSITY-B.ST", "EVO.ST", "HM-B.ST", "HEXA-B.ST", "INDU-C.ST", "INVE-B.ST", "LIFCO-B.ST",
          "NIBE-B.ST", "NDA-SE.ST", "SAAB-B.ST", "SAND.ST", "SEB-A.ST", "SKA-B.ST", "SKF-B.ST", "SCA-B.ST",
          "SHB-A.ST", "SWED-A.ST", "TEL2-B.ST", "TELIA.ST", "VOLV-B.ST"]
HORISONTER = {"1 vecka": 5, "1 månad": 21, "6 månader": 126, "1 år": 252}


def hogsta_signaler(df, n=100, tyst_dagar=504):
    """Dagar då stängningskursen för första gången på `tyst_dagar` handelsdagar slår högsta stängning de senaste n dagarna."""
    close = df["Close"]
    ny_hogsta = (close > close.shift(1).rolling(n).max()).fillna(False).values
    sign = []
    senaste = -10 ** 9
    for i in np.where(ny_hogsta)[0]:
        if i >= n + tyst_dagar and i - senaste > tyst_dagar:
            sign.append(i)
        senaste = i
    return sign


def _fram_avk(df, i, h):
    """Köp på nästa dags öppning, sälj på stängning h handelsdagar efter signalen."""
    if i + h >= len(df) or i + 1 >= len(df):
        return np.nan
    return float(df["Close"].iloc[i + h] / df["Open"].iloc[i + 1] - 1)


def _index_avk(idx, fran, till):
    if idx is None or len(idx) == 0:
        return np.nan
    a = idx["Open"].asof(fran)
    b = idx["Close"].asof(till)
    return float(b / a - 1) if a and b and not np.isnan(a) and not np.isnan(b) else np.nan


def kor_hogsta(kurser: dict, index_df, start_ar, n=100, tyst_ar=2.0):
    tyst = int(round(tyst_ar * 252))
    handelser, normal = [], []
    for ticker, df in kurser.items():
        if df is None or len(df) < n + tyst + 30:
            continue
        for i in hogsta_signaler(df, n, tyst):
            if df.index[i] < pd.Timestamp(f"{start_ar}-01-01"):
                continue
            rad = {"ticker": ticker, "start": df.index[i], "kurs": float(df["Close"].iloc[i])}
            for namn, h in HORISONTER.items():
                r = _fram_avk(df, i, h)
                rad[namn] = r
                if not np.isnan(r):
                    ri = _index_avk(index_df, df.index[i + 1], df.index[i + h])
                    rad[f"index {namn}"] = ri
            handelser.append(rad)
        # Normalläge: genomsnittlig avkastning från vilken dag som helst i samma aktie och period
        sub = df[df.index >= pd.Timestamp(f"{start_ar}-01-01")]
        if len(sub) > 300:
            o, c = df["Open"].values, df["Close"].values
            forsta = df.index.get_loc(sub.index[0])
            for namn, h in HORISONTER.items():
                idxs = np.arange(max(forsta, 1), len(df) - h - 1, 5)
                if len(idxs):
                    normal.append({"ticker": ticker, "horisont": namn,
                                   "avk": float(np.mean(c[idxs + h] / o[idxs + 1] - 1)),
                                   "andel_pos": float(np.mean(c[idxs + h] / o[idxs + 1] - 1 > 0))})
    return pd.DataFrame(handelser), pd.DataFrame(normal)


def sammanfatta_hogsta(hand: pd.DataFrame, normal: pd.DataFrame):
    rader = []
    for namn in HORISONTER:
        r = hand[namn].dropna() if namn in hand else pd.Series(dtype=float)
        if r.empty:
            continue
        idx = hand.loc[r.index, f"index {namn}"] if f"index {namn}" in hand else pd.Series(dtype=float)
        mot_index = (r - idx).dropna()
        norm = normal[normal["horisont"] == namn]
        # jämför med samma aktiers normalläge, viktat efter hur många signaler varje aktie gav
        vikter = hand.loc[r.index, "ticker"].value_counts()
        nm = norm.set_index("ticker")["avk"].reindex(vikter.index)
        normal_avk = float((nm * vikter).sum() / vikter[nm.notna()].sum()) if nm.notna().any() else np.nan
        t = float(r.mean() / (r.std(ddof=1) / np.sqrt(len(r)))) if len(r) > 2 and r.std() > 0 else np.nan
        rader.append({"Horisont": namn, "Signaler": len(r), "Snitt": float(r.mean()), "Median": float(r.median()),
                      "Andel positiva": float((r > 0).mean()), "Normalläge": normal_avk,
                      "Mot normalläge": float(r.mean() - normal_avk) if not np.isnan(normal_avk) else np.nan,
                      "Slog index": float((mot_index > 0).mean()) if len(mot_index) else np.nan,
                      "Mot index": float(mot_index.mean()) if len(mot_index) else np.nan, "t-värde": t})
    return pd.DataFrame(rader)


def langsta_tystnad(df, n=100, start_ar=None):
    """Längsta period (i år) utan ny n-dagars högsta, samt antal nya högsta, sedan start_ar."""
    close = df["Close"]
    ny = (close > close.shift(1).rolling(n).max()).fillna(False)
    if start_ar:
        ny = ny[ny.index >= pd.Timestamp(f"{start_ar}-01-01")]
    dagar = np.where(ny.values)[0]
    if len(dagar) < 2:
        return None, int(len(dagar))
    return float(np.diff(dagar).max() / 252), int(len(dagar))


# ---------- Gemensamma nyckeltal för strategier över tid ----------

def nyckeltal(varde: pd.Series):
    """Årlig avkastning, största nedgång, volatilitet och Sharpekvot (utan riskfri ränta) för en värdeserie."""
    v = varde.dropna()
    if len(v) < 30:
        return {}
    ar = (v.index[-1] - v.index[0]).days / 365.25
    r = v.pct_change().dropna()
    cagr = float((v.iloc[-1] / v.iloc[0]) ** (1 / ar) - 1) if ar > 0 else np.nan
    vol = float(r.std() * np.sqrt(252))
    return {"cagr": cagr, "maxdd": float((v / v.cummax() - 1).min()), "vol": vol,
            "sharpe": float(r.mean() * 252 / vol) if vol > 0 else np.nan, "ar": ar}


def _rantefaktor(ranta):
    return (1 + ranta) ** (1 / 252) - 1


# ---------- D. Trendfilter: 200-dagars medelvärde ----------

def trendfilter(df, start_ar, dagar=200, courtage=0.0, ranta=0.0):
    """Äg när stängningskursen ligger över sitt glidande medelvärde, annars kontanter (med ränta).
    Signalen tas vid stängning och gäller från nästa dag – inga framtidsdata."""
    c = df["Close"]
    ma = c.rolling(dagar).mean()
    over = (c > ma).astype(float)
    pos = over.shift(1)  # position under dag t bestäms av stängningen dag t-1
    r = c.pct_change()
    byte = pos.diff().abs().fillna(0)
    strat_r = pos * r + (1 - pos) * _rantefaktor(ranta) - byte * courtage
    sub = df.index >= pd.Timestamp(f"{start_ar}-01-01")
    sub &= ma.notna().values
    strat = (1 + strat_r[sub].fillna(0)).cumprod()
    hall = (1 + r[sub].fillna(0)).cumprod()
    return {"strategi": strat, "behall": hall, "pos": pos[sub], "affarer": int(byte[sub].sum()),
            "tid_i_marknaden": float(pos[sub].mean())}


def kor_trend(kurser, start_ar, dagar, courtage, ranta, andel_utv=0.7):
    rader, kurvor = [], {}
    for t, df in kurser.items():
        if df is None or len(df) < dagar + 300:
            continue
        res = trendfilter(df, start_ar, dagar, courtage, ranta)
        if len(res["strategi"]) < 300:
            continue
        kurvor[t] = res
        grans = res["strategi"].index[int(len(res["strategi"]) * andel_utv)]
        for period, mask in [("Hela perioden", slice(None)),
                             ("Utvecklingsperiod", res["strategi"].index <= grans),
                             ("Testperiod", res["strategi"].index > grans)]:
            s, h = res["strategi"][mask], res["behall"][mask]
            ks, kh = nyckeltal(s), nyckeltal(h)
            if not ks:
                continue
            rader.append({"ticker": t, "period": period, "cagr_s": ks["cagr"], "cagr_h": kh["cagr"],
                          "dd_s": ks["maxdd"], "dd_h": kh["maxdd"], "sharpe_s": ks["sharpe"], "sharpe_h": kh["sharpe"],
                          "vol_s": ks["vol"], "vol_h": kh["vol"], "affarer": res["affarer"],
                          "tid": res["tid_i_marknaden"]})
    return pd.DataFrame(rader), kurvor


# ---------- E. Swing på stöd och motstånd med stop-loss ----------

def pivot_toppar(df: pd.DataFrame, k: int = 10) -> pd.Series:
    """Lokala toppar (High högst inom ±k dagar), indexerade på dagen då toppen blev bekräftad."""
    high = df["High"]
    fonster = high.rolling(2 * k + 1, center=True).max()
    toppar = high[high == fonster]
    bekraftad = [df.index[min(df.index.get_loc(d) + k, len(df) - 1)] for d in toppar.index]
    return pd.Series(toppar.values, index=pd.DatetimeIndex(bekraftad)).sort_index()


def swing(df, start_ar, narhet=0.02, stop_under=0.02, mal_reserv=0.10, max_dagar=60, courtage=0.0, k=10, filt=None):
    """Köp när dagens lägsta kurs når ett stöd (inom `narhet`) och dagen stänger över stödet och över öppningen (studs).
    Köp på nästa dags öppning. Stop-loss `stop_under` under stödet. Sälj vid närmaste motstånd ovanför (bekräftad topp),
    annars vid +`mal_reserv`. Sälj senast efter `max_dagar`. En affär i taget."""
    bottnar, toppar = pivot_bottnar(df, k), pivot_toppar(df, k)
    filt = filt or {}
    if filt:
        import indikatorer as I
        cs = df["Close"]
        f_trend = (cs > cs.rolling(200).mean()).values
        f_avst = (cs / cs.rolling(50).mean() - 1).values
        f_rsi = I.rsi(cs).values
        f_candle = I.positiv_candle_serie(df).values
    o, h, l, c = (df[x].values for x in ("Open", "High", "Low", "Close"))
    idx = df.index
    start_i = max(int(np.searchsorted(idx, pd.Timestamp(f"{start_ar}-01-01"))), 260)
    affarer = []
    i = start_i
    b_dat, b_val = bottnar.index.values, bottnar.values
    t_dat, t_val = toppar.index.values, toppar.values
    ett_ar = np.timedelta64(365, "D")
    while i < len(df) - 2:
        d = idx[i]
        dv = d.to_datetime64()
        a_, b_ = np.searchsorted(b_dat, dv - ett_ar, side="right"), np.searchsorted(b_dat, dv, side="right")
        kand = b_val[a_:b_]
        kand = kand[kand < c[i]]
        signal = None
        if len(kand):
            stod = float(kand.max())  # närmaste stöd under kursen
            if l[i] <= stod * (1 + narhet) and c[i] > stod and c[i] > o[i]:
                signal = stod
                if filt.get("trend") and not f_trend[i]:
                    signal = None
                if signal and filt.get("avst50") is not None and not (f_avst[i] <= filt["avst50"]):
                    signal = None
                if signal and filt.get("rsi") is not None and not (f_rsi[i] < filt["rsi"]):
                    signal = None
                if signal and filt.get("candle") and not f_candle[i]:
                    signal = None
        if signal is None:
            i += 1
            continue
        inkop_i = i + 1
        inkop = o[inkop_i]
        stop = signal * (1 - stop_under)
        if inkop <= stop:
            i += 1
            continue
        a_, b_ = np.searchsorted(t_dat, dv - ett_ar, side="right"), np.searchsorted(t_dat, dv, side="right")
        mot = t_val[a_:b_]
        mot = mot[mot > inkop * 1.01]
        mal = float(mot.min()) if len(mot) else inkop * (1 + mal_reserv)
        utfall, salj_i, orsak = None, None, None
        for j in range(inkop_i, min(inkop_i + max_dagar, len(df))):
            if l[j] <= stop:  # stop-loss först om båda nås samma dag (försiktigt antagande)
                utfall, salj_i, orsak = min(stop, o[j]) if j > inkop_i else stop, j, "Stop-loss"
                break
            if h[j] >= mal:
                utfall, salj_i, orsak = max(mal, o[j]) if j > inkop_i else mal, j, "Motstånd"
                break
        if utfall is None:
            salj_i = min(inkop_i + max_dagar - 1, len(df) - 1)
            utfall, orsak = c[salj_i], "Tiden ute"
        avk = (utfall * (1 - courtage)) / (inkop * (1 + courtage)) - 1
        dagar = salj_i - inkop_i + 1
        # Jämförelse: att bara äga aktien lika många dagar från samma dag
        jfr = c[min(inkop_i + dagar - 1, len(df) - 1)] / o[inkop_i] - 1
        affarer.append({"start": idx[inkop_i], "inkop": float(inkop), "stod": signal, "stop": float(stop), "mal": float(mal),
                        "salj": float(utfall), "datum_salj": idx[salj_i], "avk": float(avk), "dagar": int(dagar),
                        "orsak": orsak, "jfr": float(jfr)})
        i = salj_i + 1
    return pd.DataFrame(affarer)


def kor_swing(kurser, start_ar, **kw):
    delar = []
    for t, df in kurser.items():
        if df is None or len(df) < 400:
            continue
        a = swing(df, start_ar, **kw)
        if len(a):
            a["ticker"] = t
            delar.append(a)
    return pd.concat(delar, ignore_index=True) if delar else pd.DataFrame()


def sammanfatta_swing(a: pd.DataFrame):
    if a.empty:
        return {}
    vinst, forlust = a[a["avk"] > 0]["avk"], a[a["avk"] <= 0]["avk"]
    pf = float(vinst.sum() / -forlust.sum()) if len(forlust) and forlust.sum() < 0 else np.nan
    t = float(a["avk"].mean() / (a["avk"].std(ddof=1) / np.sqrt(len(a)))) if len(a) > 2 and a["avk"].std() > 0 else np.nan
    return {"antal": len(a), "traffsakerhet": float((a["avk"] > 0).mean()), "snitt": float(a["avk"].mean()),
            "median": float(a["avk"].median()), "snittvinst": float(vinst.mean()) if len(vinst) else np.nan,
            "snittforlust": float(forlust.mean()) if len(forlust) else np.nan, "profitfaktor": pf,
            "dagar": float(a["dagar"].mean()), "jfr": float(a["jfr"].mean()), "t": t,
            "orsaker": a["orsak"].value_counts(normalize=True).to_dict()}


# ---------- F. Torrt krut: kontanter som köper vid börsfall ----------

def krut_ett_fonster(c: np.ndarray, i0, horisont, reserv=0.2, nivaer=(0.10, 0.20), ranta_d=0.0, courtage=0.0):
    """Fullt investerad jämfört med (1-reserv) investerat + reserv i kontanter. Reserven köper i lika delar
    när kursen fallit till varje nivå under toppen (räknat från start). När kursen gör ny topp efter att reserven
    använts byggs reserven upp igen (sälj ner till 1-reserv)."""
    slut = min(i0 + horisont, len(c) - 1)
    p0 = c[i0]
    full = (1 - courtage) / p0
    andelar = (1 - reserv) * (1 - courtage) / p0
    kassa = reserv
    topp = p0
    anvanda = [False] * len(nivaer)
    kop = 0
    v_full, v_krut = [], []
    for j in range(i0 + 1, slut + 1):
        pris = c[j]
        kassa *= 1 + ranta_d
        if pris > topp:
            topp = pris
            if any(anvanda):  # ny topp: bygg upp reserven igen
                varde = andelar * pris + kassa
                mal_kassa = reserv * varde
                if kassa < mal_kassa:
                    salj = (mal_kassa - kassa) / pris
                    andelar -= salj
                    kassa += salj * pris * (1 - courtage)
                anvanda = [False] * len(nivaer)
        fall = 1 - pris / topp
        for n, niva in enumerate(nivaer):
            if not anvanda[n] and fall >= niva and kassa > 0:
                belopp = min(kassa, reserv / len(nivaer) * (andelar * pris + kassa) / (1.0))
                belopp = min(kassa, belopp)
                andelar += belopp * (1 - courtage) / pris
                kassa -= belopp
                anvanda[n] = True
                kop += 1
        v_full.append(full * pris)
        v_krut.append(andelar * pris + kassa)
    vf, vk = np.array(v_full), np.array(v_krut)

    def dd(v):
        return float((v / np.maximum.accumulate(v) - 1).min()) if len(v) else np.nan
    return {"full": vf[-1] - 1, "krut": vk[-1] - 1, "skillnad": vk[-1] - vf[-1], "dd_full": dd(vf), "dd_krut": dd(vk),
            "kop": kop}


def kor_krut(kurser, start_ar, horisont_man, reserv, nivaer, ranta, courtage):
    rader = []
    h = horisont_man * HANDELSDAGAR_PER_MAN
    for t, df in kurser.items():
        if df is None or len(df) < 400:
            continue
        c = df["Close"].values
        for i0 in startpunkter(df, start_ar, h):
            r = krut_ett_fonster(c, i0, h, reserv, nivaer, _rantefaktor(ranta), courtage)
            r["ticker"], r["start"] = t, df.index[i0]
            rader.append(r)
    return pd.DataFrame(rader)



# ---------- G. Kombinationstest: vad tillför varje filter? ----------

def kor_kombination(kurser, start_ar, filter_val: dict, **kw):
    """Kör swingregeln utan filter, med ett filter i taget och med alla. filter_val t.ex.
    {"trend": True, "avst50": 0.15, "rsi": 40, "candle": True}."""
    varianter = {"Bara studs på stöd": {}}
    namn = {"trend": "+ Över SMA 200", "avst50": "+ Inte rusat", "rsi": "+ RSI-svacka", "candle": "+ Positiv candle"}
    for k, v in filter_val.items():
        varianter[namn[k]] = {k: v}
    if len(filter_val) > 1:
        varianter["Alla filter"] = dict(filter_val)
    ut = []
    affarer = {}
    for vnamn, filt in varianter.items():
        delar = []
        for t, df in kurser.items():
            if df is None or len(df) < 400:
                continue
            a = swing(df, start_ar, filt=filt, **kw)
            if len(a):
                a["ticker"] = t
                delar.append(a)
        a = pd.concat(delar, ignore_index=True) if delar else pd.DataFrame()
        affarer[vnamn] = a
        if a.empty:
            ut.append({"Variant": vnamn, "antal": 0})
            continue
        grans = a["start"].min() + (a["start"].max() - a["start"].min()) * 0.7
        s_ = sammanfatta_swing(a)
        utv, test = a[a["start"] <= grans], a[a["start"] > grans]
        ut.append({"Variant": vnamn, "antal": s_["antal"], "snitt": s_["snitt"], "jfr": s_["jfr"],
                   "traff": s_["traffsakerhet"], "pf": s_["profitfaktor"], "t": s_["t"],
                   "utv": float(utv["avk"].mean()) if len(utv) else np.nan,
                   "test": float(test["avk"].mean()) if len(test) else np.nan})
    return pd.DataFrame(ut), affarer
