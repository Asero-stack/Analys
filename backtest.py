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
