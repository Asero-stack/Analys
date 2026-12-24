"""Signaler för screeningen: tolv indikatorer som var och en ger grön (+1), neutral (0) eller röd (−1).

Varje signal bygger på dokumenterad forskning och räknas bara på data fram till idag.
Gränserna är tumregler och kan justeras i GRANSER.
"""
import numpy as np
import pandas as pd

import indikatorer as I

# Sektor-ETF:er som global sektortrend (Yahoo-sektor → amerikansk SPDR-fond)
SEKTOR_ETF = {"Technology": "XLK", "Healthcare": "XLV", "Consumer Defensive": "XLP", "Industrials": "XLI",
              "Consumer Cyclical": "XLY", "Communication Services": "XLC", "Basic Materials": "XLB", "Energy": "XLE",
              "Financial Services": "XLF", "Real Estate": "XLRE", "Utilities": "XLU"}

SIGNALER = {
    # nyckel: (kort namn, grupp, förklaring, forskning)
    "rs": ("Relativ styrka", "Momentum", "Aktiens utveckling senaste 6 månaderna minus indexets. Grön om aktien slagit index med mer än 5 procentenheter.",
           "Jegadeesh & Titman (1993)"),
    "mom": ("Momentum 12–1", "Momentum", "Utveckling senaste 12 månaderna utom den sista. Grön över +10 %, röd under −10 %.",
            "Jegadeesh & Titman (1993), Asness m.fl. (2013)"),
    "hog52": ("Nära 52v-högsta", "Momentum", "Avstånd till högsta kursen senaste året. Grön inom 5 % från toppen, röd mer än 30 % under eller nära 52-veckors lägsta.",
              "George & Hwang (2004)"),
    "sma": ("SMA 50/200", "Trend", "Grön när kurs > SMA 50 > SMA 200 (stigande trend). Röd när kurs < SMA 50 < SMA 200.",
            "Brock, Lakonishok & LeBaron (1992), Faber (2007)"),
    "stod": ("Stöd/motstånd", "Trend", "Grön inom 3 % över ett horisontellt stöd (kort stop-loss). Röd inom 2 % under ett motstånd.",
             "Osler (2000)"),
    "reversal": ("Kortsiktig reversal", "Timing", "Grön när aktien fallit mer än 6 % senaste månaden men ligger i upptrend (köpläge i trenden). Röd när den stigit mer än 15 % på en månad.",
                 "Lehmann (1990), Jegadeesh (1990)"),
    "volym": ("Volym", "Timing", "Relativ volym: snittet senaste 5 dagarna mot 50 dagar. Grön vid hög volym och stigande kurs (köpare kliver in), röd vid hög volym och fallande kurs.",
              "Lee & Swaminathan (2000)"),
    "rsi": ("RSI 14", "Oscillatorer", "Grön när RSI är under 45 i en upptrend (svacka att köpa) eller just vänt upp från under 30. Röd över 70 (överköpt).",
            "Wilder (1978); Connors & Alvarez (2009) om korta svackor i upptrend"),
    "macd": ("MACD", "Oscillatorer", "MACD (12, 26, 9). Grön när MACD-linjen ligger över signallinjen och histogrammet stiger, eller korsat upp senaste 5 dagarna. Röd när den ligger under och histogrammet faller.",
             "Appel (1979); svagt stöd ensam – bäst som bekräftelse"),
    "candle": ("Candlestick", "Candlesticks", "Senaste mönstret de 3 senaste dagarna. Grön vid Hammer eller Bullish engulfing, röd vid Shooting star eller Bearish engulfing. Doji = osäkerhet (neutral). Starkast vid ett stöd eller motstånd.",
               "Nison (1991); Marshall, Young & Rose (2006) – svagt stöd ensam, använd som bekräftelse"),
    "marknad": ("Marknad", "Marknad och sektor", "Grön när index ligger över sitt 200-dagars medelvärde, röd under.",
                "Faber (2007)"),
    "sektor": ("Sektor", "Marknad och sektor", "Global sektortrend (amerikansk sektorfond som mått): grön över SMA 200 och starkare än S&P 500 senaste 3 månaderna, röd under SMA 200 och svagare.",
               "Moskowitz & Grinblatt (1999)"),
    "rapport": ("Rapportreaktion", "Rapporter och analytiker", "Kursreaktion på senaste rapporten jämfört med index. Grön över +3 %, röd under −3 %. Kursen fortsätter ofta i samma riktning några veckor.",
                "Bernard & Thomas (1989)"),
    "revision": ("Prognosrevisioner", "Rapporter och analytiker", "Hur analytikernas vinstprognos ändrats senaste 3 månaderna. Grön vid höjning över 2 %, röd vid sänkning över 2 %.",
                 "Chan, Jegadeesh & Lakonishok (1996)"),
    "insider": ("Insiderköp", "Rapporter och analytiker", "Grön om insiders köpt fler gånger än de sålt senaste 12 månaderna. Försäljningar ger ingen röd signal – insiders säljer av många skäl.",
                "Lakonishok & Lee (2001), Cohen, Malloy & Pomorski (2012)"),
}
GRUPPER = ["Momentum", "Trend", "Timing", "Oscillatorer", "Candlesticks", "Marknad och sektor", "Rapporter och analytiker"]
TEKNISKA = ["rs", "mom", "hog52", "sma", "stod", "reversal", "volym", "rsi", "macd", "candle", "marknad"]
TEKNISKA_GRUPPER = ["Momentum", "Trend", "Timing", "Oscillatorer", "Candlesticks", "Marknad och sektor"]
FUNDAMENTALA = ["sektor", "rapport", "revision", "insider"]


def _c(s):
    s = s.copy()
    idx = pd.DatetimeIndex(s.index)
    s.index = (idx.tz_localize(None) if idx.tz is not None else idx).normalize()
    return s[~s.index.duplicated(keep="last")].sort_index().dropna()


def _avk(c, dagar, hoppa=0):
    if len(c) <= dagar + hoppa:
        return None
    return float(c.iloc[-1 - hoppa] / c.iloc[-1 - dagar] - 1)


def _ut(status, varde, text):
    return {"status": status, "varde": varde, "text": text}


def _pct(x, dec=0, sign=True):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "–"
    s = f"{x * 100:.{dec}f} %".replace(".", ",").replace("-", "−")
    return ("+" + s) if sign and x > 0 else s


def trendlage(index_kurs: pd.Series | None):
    """Över eller under SMA 200 – används för både marknad och sektor."""
    if index_kurs is None or len(index_kurs) < 210:
        return None
    c = _c(index_kurs)
    return float(c.iloc[-1] / c.iloc[-200:].mean() - 1)


def berakna(d: dict, index_kurs: pd.Series | None = None, sektor_kurs: pd.Series | None = None,
            sp500: pd.Series | None = None) -> dict:
    """Alla signaler för en aktie. Returnerar {nyckel: {status, varde, text}}. d behöver minst 'hist'."""
    ut = {k: _ut(None, None, "Data saknas") for k in SIGNALER}
    h = d.get("hist")
    if h is None or h.empty or len(h) < 260:
        return ut
    df = h[[k for k in ("Open", "High", "Low", "Close", "Volume") if k in h.columns]].copy()
    idx = pd.DatetimeIndex(df.index)
    df.index = (idx.tz_localize(None) if idx.tz is not None else idx).normalize()
    df = df[~df.index.duplicated(keep="last")].dropna(subset=["Close"])
    c = df["Close"]
    pris = float(c.iloc[-1])
    ic = _c(index_kurs) if index_kurs is not None and len(index_kurs) > 260 else None

    # Relativ styrka 6 mån
    a6 = _avk(c, 126)
    if ic is not None and a6 is not None:
        rs = a6 - (_avk(ic, 126) or 0)
        ut["rs"] = _ut(1 if rs > 0.05 else -1 if rs < -0.05 else 0, rs, f"{_pct(rs)} mot index (6 mån)")
    # Momentum 12–1
    m = _avk(c, 252, 21)
    if m is not None:
        ut["mom"] = _ut(1 if m > 0.10 else -1 if m < -0.10 else 0, m, f"{_pct(m)} (12 mån exkl. senaste)")
    # Närhet till 52-veckors högsta/lägsta
    ar = c.iloc[-252:]
    hog, lag = float(ar.max()), float(ar.min())
    fr_hog, fr_lag = pris / hog - 1, pris / lag - 1
    st52 = 1 if fr_hog >= -0.05 else -1 if (fr_hog < -0.30 or fr_lag <= 0.05) else 0
    ut["hog52"] = _ut(st52, fr_hog, f"{_pct(fr_hog)} från 52v-högsta, {_pct(fr_lag)} över 52v-lägsta")
    # SMA 50/200
    s50, s200 = float(c.iloc[-50:].mean()), float(c.iloc[-200:].mean())
    kors = ""
    if len(c) > 220:
        s50f, s200f = c.rolling(50).mean(), c.rolling(200).mean()
        diff = (s50f - s200f).iloc[-20:]
        if (diff.iloc[0] < 0 < diff.iloc[-1]):
            kors = " · golden cross senaste månaden"
        elif (diff.iloc[0] > 0 > diff.iloc[-1]):
            kors = " · death cross senaste månaden"
    st_sma = 1 if pris > s50 > s200 else -1 if pris < s50 < s200 else 0
    ut["sma"] = _ut(st_sma, pris / s200 - 1, f"Kurs {_pct(pris / s50 - 1)} mot SMA 50, {_pct(pris / s200 - 1)} mot SMA 200{kors}")
    # Stöd och motstånd
    try:
        stod, mot = I.narmaste_nivaer(df)
    except Exception:
        stod, mot = [], []
    till_stod = (pris / stod[0] - 1) if stod else None
    till_mot = (mot[0] / pris - 1) if mot else None
    if till_stod is not None or till_mot is not None:
        st_s = 1 if (till_stod is not None and till_stod <= 0.03) else -1 if (till_mot is not None and till_mot <= 0.02) else 0
        ut["stod"] = _ut(st_s, till_stod, f"{_pct(till_stod, 1, False)} över stöd, {_pct(till_mot, 1, False)} till motstånd")
    # Kortsiktig reversal
    m1 = _avk(c, 21)
    if m1 is not None:
        st_r = 1 if (m1 < -0.06 and pris > s200) else -1 if m1 > 0.15 else 0
        ut["reversal"] = _ut(st_r, m1, f"{_pct(m1)} senaste månaden" + (" i upptrend" if pris > s200 else ""))
    # Volym
    if "Volume" in df and df["Volume"].iloc[-60:].sum() > 0:
        v = df["Volume"]
        rvol = float(v.iloc[-5:].mean() / max(v.iloc[-55:-5].mean(), 1))
        a5 = _avk(c, 5) or 0
        st_v = 1 if (rvol > 1.3 and a5 > 0) else -1 if (rvol > 1.3 and a5 < 0) else 0
        ut["volym"] = _ut(st_v, rvol, f"Relativ volym {rvol:.1f}× · kurs {_pct(a5, 1)} senaste veckan".replace(".", ","))
    # RSI 14
    r = I.rsi(c)
    if len(r.dropna()) > 20:
        rv = float(r.iloc[-1])
        upp30 = bool((r.iloc[-6:-1] < 30).any() and rv >= 30)
        st_rsi = 1 if ((rv < 45 and pris > s200) or upp30) else -1 if rv > 70 else 0
        ut["rsi"] = _ut(st_rsi, rv, f"RSI {rv:.0f}" + (" – vände upp från under 30" if upp30 else " i upptrend" if (rv < 45 and pris > s200) else
                                                       " – överköpt" if rv > 70 else ""))
    # MACD 12/26/9
    if len(c) > 60:
        e12, e26 = c.ewm(span=12, adjust=False).mean(), c.ewm(span=26, adjust=False).mean()
        macd = e12 - e26
        sig = macd.ewm(span=9, adjust=False).mean()
        hist = macd - sig
        over = bool(macd.iloc[-1] > sig.iloc[-1])
        stiger = bool(hist.iloc[-1] > hist.iloc[-2])
        d_ = (macd - sig).iloc[-6:]
        korsupp = bool(((d_.shift(1) < 0) & (d_ > 0)).iloc[1:].any())
        korsned = bool(((d_.shift(1) > 0) & (d_ < 0)).iloc[1:].any())
        st_m = 1 if ((over and stiger) or korsupp) else -1 if ((not over) and not stiger) or korsned else 0
        txt = ("Korsade upp senaste 5 dagarna" if korsupp else "Korsade ned senaste 5 dagarna" if korsned else
               ("Över" if over else "Under") + " signallinjen, histogrammet " + ("stiger" if stiger else "faller"))
        ut["macd"] = _ut(st_m, float(hist.iloc[-1] / pris), txt)
        ut["macd"]["over"], ut["macd"]["korsupp"] = over, korsupp
    # Candlestick-mönster senaste 3 dagarna
    if all(k in df for k in ("Open", "High", "Low")):
        try:
            cd = I.candles(df, 3)
        except Exception:
            cd = pd.DataFrame()
        if len(cd):
            tydliga = cd[cd["riktning"] != "Neutral"]
            rad = (tydliga if len(tydliga) else cd).iloc[-1]
            st_c = {"Positiv": 1, "Negativ": -1}.get(rad["riktning"], 0)
            ut["candle"] = _ut(st_c, rad["monster"], f"{rad['monster']} {pd.Timestamp(rad['datum']).date()}")
        else:
            ut["candle"] = _ut(0, None, "Inget mönster senaste 3 dagarna")
    # Marknad
    tl = trendlage(index_kurs)
    if tl is not None:
        ut["marknad"] = _ut(1 if tl > 0 else -1, tl, f"Index {_pct(tl, 1)} mot SMA 200")
    # Sektor
    st_ = trendlage(sektor_kurs)
    if st_ is not None:
        sk = _c(sektor_kurs)
        rel = None
        if sp500 is not None and len(sp500) > 70:
            rel = (_avk(sk, 63) or 0) - (_avk(_c(sp500), 63) or 0)
        status = 1 if (st_ > 0 and (rel is None or rel > 0)) else -1 if (st_ < 0 and (rel is None or rel < 0)) else 0
        ut["sektor"] = _ut(status, st_, f"Sektorfond {_pct(st_, 1)} mot SMA 200" + (f", {_pct(rel, 1)} mot S&P 500 (3 mån)" if rel is not None else ""))
    # Rapportreaktion
    try:
        idx_df = pd.DataFrame({"Close": ic}) if ic is not None else None
        rr = I.rapportreaktioner(df, d.get("rapportdatum"), idx_df, antal=1)
    except Exception:
        rr = pd.DataFrame()
    if not rr.empty:
        r0 = rr.iloc[0]
        reak = float(r0["reaktion"])
        dagar = (pd.Timestamp.now().normalize() - pd.Timestamp(r0["datum"])).days
        st_rr = (1 if reak > 0.03 else -1 if reak < -0.03 else 0) if dagar <= 100 else 0
        ut["rapport"] = _ut(st_rr, reak, f"{_pct(reak, 1)} mot index ({pd.Timestamp(r0['datum']).date()})" + ("" if dagar <= 100 else " – äldre än 100 dagar"))
    # Prognosrevisioner
    et = d.get("eps_trend")
    if et is not None and not et.empty and "current" in et.columns:
        for rad in ("0y", "+1y"):
            if rad in et.index:
                nu, forr = et.loc[rad].get("current"), et.loc[rad].get("90daysAgo")
                if nu is not None and forr and forr == forr and forr != 0:
                    rev = float(nu / forr - 1)
                    ut["revision"] = _ut(1 if rev > 0.02 else -1 if rev < -0.02 else 0, rev, f"{_pct(rev, 1)} på 3 mån ({'i år' if rad == '0y' else 'nästa år'})")
                    break
    # Insiderköp
    ins = d.get("insiders")
    if ins is not None and not ins.empty:
        try:
            t = ins.copy()
            datumkol = next((k for k in ("Start Date", "Date") if k in t.columns), None)
            if datumkol:
                t[datumkol] = pd.to_datetime(t[datumkol], errors="coerce")
                t = t[t[datumkol] >= pd.Timestamp.now() - pd.Timedelta(days=365)]
            txt = t.get("Text", pd.Series("", index=t.index)).astype(str).str.lower()
            kop = int(txt.str.contains("purchase|buy").sum())
            salj = int(txt.str.contains("sale|sell").sum())
            ut["insider"] = _ut(1 if kop > salj and kop > 0 else 0, kop, f"{kop} köp, {salj} försäljningar senaste 12 mån")
        except Exception:
            pass
    return ut


def poang(sig: dict) -> tuple:
    """(summa, antal med data)."""
    kanda = [v["status"] for v in sig.values() if v["status"] is not None]
    return sum(kanda), len(kanda)


PRICKAR = {1: "🟢", 0: "⚪", -1: "🔴", None: "▫️"}


def poang_for(sig: dict, nycklar: list) -> tuple:
    kanda = [sig[k]["status"] for k in nycklar if k in sig and sig[k]["status"] is not None]
    return sum(kanda), len(kanda)


def marknadstrend(index_kurs: pd.Series | None) -> dict | None:
    """Marknadens trend utifrån indexet: Upptrend, Nedtrend eller Sidled."""
    if index_kurs is None or len(index_kurs) < 260:
        return None
    c = _c(index_kurs)
    s50, s200 = float(c.iloc[-50:].mean()), float(c.iloc[-200:].mean())
    s200_forr = float(c.iloc[-221:-21].mean())
    pris = float(c.iloc[-1])
    lut = s200 / s200_forr - 1
    if pris > s200 and lut > 0:
        trend, farg = "Upptrend", "#0F766E"
    elif pris < s200 and lut < 0:
        trend, farg = "Nedtrend", "#B42318"
    else:
        trend, farg = "Sidled", "#A16207"
    return {"trend": trend, "farg": farg, "pris": pris, "avst200": pris / s200 - 1, "avst50": pris / s50 - 1, "lutning": lut,
            "m1": _avk(c, 21), "m3": _avk(c, 63), "m12": _avk(c, 252), "rsi": float(I.rsi(c).iloc[-1]),
            "datum": c.index[-1]}


def klartext(sig: dict) -> tuple:
    """Läget i klartext utifrån signalerna. Returnerar (text, färg)."""
    st_ = lambda k: (sig.get(k) or {}).get("status")
    rsi = (sig.get("rsi") or {}).get("varde")
    if st_("sma") == -1:
        return ("Nedtrend – undvik", "#B42318") if (rsi is None or rsi > 30) else ("Nedtrend · översåld", "#C2410C")
    if rsi is not None and rsi > 70:
        return "Upptrend · överköpt", "#A16207"
    if st_("hog52") == 1 and st_("volym") == 1:
        return "Utbrott nära toppen", "#0F766E"
    if st_("sma") == 1 and (st_("reversal") == 1 or (rsi is not None and rsi < 45) or st_("stod") == 1):
        return "Upptrend · svacka (köpläge)", "#0F766E"
    if st_("sma") == 1:
        return "Upptrend", "#2F8F83"
    return "Sidled / osäker", "#6B7280"


def gruppsumma(sig: dict, grupp: str) -> tuple:
    """(gröna, röda, antal med data) för en grupp tekniska signaler."""
    k = [x for x in TEKNISKA if SIGNALER[x][1] == grupp]
    st_ = [sig[x]["status"] for x in k if x in sig and sig[x]["status"] is not None]
    return sum(1 for v in st_ if v == 1), sum(1 for v in st_ if v == -1), len(k)
