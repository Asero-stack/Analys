"""Tekniska indikatorer – används av teknisk analys, screening och backtest.

Alla funktioner tar en DataFrame med Open, High, Low, Close (dagsdata) och tittar bara bakåt.
"""
import numpy as np
import pandas as pd


def sma(c: pd.Series, n: int) -> pd.Series:
    return c.rolling(n).mean()


def rsi(c: pd.Series, n: int = 14) -> pd.Series:
    """RSI enligt Wilder (1978)."""
    d = c.diff()
    upp = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    ner = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    rs = upp / ner.replace(0, np.nan)
    return (100 - 100 / (1 + rs)).fillna(100)


def avstand(c: pd.Series, n: int) -> pd.Series:
    """Hur många procent kursen ligger över (+) eller under (−) sitt n-dagars medelvärde."""
    return c / sma(c, n) - 1


def stadium(c: pd.Series, n: int = 150, lutning_dagar: int = 20, platt: float = 0.005):
    """Weinsteins fyra stadier utifrån 30-veckors (≈150 dagars) medelvärde och dess lutning.
    1 = botten (platt, kursen runt medelvärdet), 2 = uppgång, 3 = topp, 4 = nedgång."""
    ma = sma(c, n)
    if ma.dropna().empty or len(ma.dropna()) < lutning_dagar + 1:
        return None, None
    lut = float(ma.iloc[-1] / ma.iloc[-1 - lutning_dagar] - 1)
    over = c.iloc[-1] > ma.iloc[-1]
    if lut > platt and over:
        s = 2
    elif lut < -platt and not over:
        s = 4
    else:
        # platt medelvärde: botten om kursen kommer från en nedgång, annars topp
        fore = float(ma.iloc[-1] / ma.iloc[max(-len(ma), -1 - 6 * lutning_dagar)] - 1)
        s = 1 if fore < 0 else 3
    return s, lut


STADIER = {1: "Stadium 1 – botten", 2: "Stadium 2 – uppgång", 3: "Stadium 3 – topp", 4: "Stadium 4 – nedgång"}


def pivot_nivaer(df: pd.DataFrame, k: int = 10, dagar: int = 365):
    """Stöd (bottnar) och motstånd (toppar) som var bekräftade senast idag, det senaste året."""
    low, high = df["Low"], df["High"]
    bott = low[low == low.rolling(2 * k + 1, center=True).min()]
    topp = high[high == high.rolling(2 * k + 1, center=True).max()]
    grans = df.index[-1] - pd.Timedelta(days=dagar)
    sista_bekraftade = df.index[-1 - k] if len(df) > k else df.index[0]
    bott = bott[(bott.index >= grans) & (bott.index <= sista_bekraftade)]
    topp = topp[(topp.index >= grans) & (topp.index <= sista_bekraftade)]
    return bott, topp


def narmaste_nivaer(df, antal=2, min_avstand=0.02, k=10):
    """Närmaste stöd under och motstånd över dagens kurs, sammanslagna om de ligger inom 2 %."""
    pris = float(df["Close"].iloc[-1])
    bott, topp = pivot_nivaer(df, k)

    def sla_ihop(varden, fallande):
        ut = []
        for x in sorted(varden, reverse=fallande):
            if not ut or abs(x / ut[-1] - 1) > min_avstand:
                ut.append(float(x))
            if len(ut) == antal:
                break
        return ut
    stod = sla_ihop([x for x in bott.values if x < pris], fallande=True)
    mot = sla_ihop([x for x in topp.values if x > pris], fallande=False)
    return stod, mot


def candles(df: pd.DataFrame, dagar: int = 60) -> pd.DataFrame:
    """Klassiska candlestick-mönster de senaste `dagar` dagarna. Returnerar datum, mönster och riktning."""
    o, h, l, c = (df[x] for x in ("Open", "High", "Low", "Close"))
    kropp = (c - o).abs()
    spann = (h - l).replace(0, np.nan)
    over = h - np.maximum(o, c)
    under = np.minimum(o, c) - l
    ned_fore = c.shift(1) < c.shift(5)  # kort nedgång före
    upp_fore = c.shift(1) > c.shift(5)
    m = {
        "Hammer": (under >= 2 * kropp) & (over <= kropp * 0.5) & (kropp / spann > 0.1) & ned_fore,
        "Shooting star": (over >= 2 * kropp) & (under <= kropp * 0.5) & (kropp / spann > 0.1) & upp_fore,
        "Bullish engulfing": (c > o) & (c.shift(1) < o.shift(1)) & (c >= o.shift(1)) & (o <= c.shift(1)) & ned_fore,
        "Bearish engulfing": (c < o) & (c.shift(1) > o.shift(1)) & (c <= o.shift(1)) & (o >= c.shift(1)) & upp_fore,
        "Doji": kropp / spann < 0.1,
    }
    riktning = {"Hammer": "Positiv", "Bullish engulfing": "Positiv", "Shooting star": "Negativ",
                "Bearish engulfing": "Negativ", "Doji": "Neutral"}
    rader = []
    sista = df.index[-dagar:] if len(df) > dagar else df.index
    for namn, mask in m.items():
        for d in mask[mask.fillna(False)].index:
            if d in sista:
                rader.append({"datum": d, "monster": namn, "riktning": riktning[namn], "kurs": float(c.loc[d])})
    return pd.DataFrame(rader).sort_values("datum") if rader else pd.DataFrame(columns=["datum", "monster", "riktning", "kurs"])


def lage(df: pd.DataFrame):
    """Allt om dagsläget i en dict – används av teknisk analys och screening."""
    c = df["Close"]
    pris = float(c.iloc[-1])
    r = rsi(c)
    s, lut = stadium(c)
    stod, mot = narmaste_nivaer(df)
    cd = candles(df, 10)
    senaste_candle = cd.iloc[-1].to_dict() if len(cd) else None
    return {
        "pris": pris, "datum": df.index[-1],
        "sma50": float(sma(c, 50).iloc[-1]) if len(c) >= 50 else None,
        "sma200": float(sma(c, 200).iloc[-1]) if len(c) >= 200 else None,
        "avst50": float(avstand(c, 50).iloc[-1]) if len(c) >= 50 else None,
        "avst200": float(avstand(c, 200).iloc[-1]) if len(c) >= 200 else None,
        "rsi": float(r.iloc[-1]), "stadium": s, "lutning": lut,
        "stod": stod, "mot": mot,
        "till_stod": (pris / stod[0] - 1) if stod else None,
        "till_mot": (mot[0] / pris - 1) if mot else None,
        "candle": senaste_candle,
        "forandring_1m": float(c.iloc[-1] / c.iloc[-22] - 1) if len(c) > 22 else None,
    }


def swing_filter(l: dict, max_avst50=0.15, rsi_max=40, nara_stod=0.03):
    """Det föreslagna swing-systemet som en lista med (villkor, uppfyllt, förklaring)."""
    v = [
        ("Över 200-dagars medelvärdet", l["avst200"] is not None and l["avst200"] > 0,
         "Trendfilter: köp bara i upptrend."),
        (f"Högst {round(max_avst50 * 100)} % över 50-dagars medelvärdet", l["avst50"] is not None and l["avst50"] <= max_avst50,
         "Undvik att jaga en aktie som redan rusat."),
        (f"Nära ett stöd (inom {round(nara_stod * 100)} %)", l["till_stod"] is not None and l["till_stod"] <= nara_stod,
         "Köp nära stödet så att stop-lossen blir kort."),
        (f"RSI under {rsi_max}", l["rsi"] < rsi_max, "Köp på en tillfällig svacka i upptrenden."),
        ("Positiv candle senaste dagarna (bonus)", bool(l["candle"]) and l["candle"]["riktning"] == "Positiv",
         "Bekräftelse – inget krav."),
    ]
    return v


# ---------- Är nyheterna inräknade? ----------

def _naiv_dag(ts):
    ts = pd.Timestamp(ts)
    return (ts.tz_convert(None) if ts.tzinfo else ts).normalize()


def rapportreaktioner(df: pd.DataFrame, rapporter: pd.DataFrame, index_df=None, antal=8):
    """För varje passerad rapport: överraskning, uppgång 20 dagar före, reaktion (dagen före → dagen efter),
    och utveckling 20 dagar efter. Reaktionen jämförs med index om det finns."""
    if rapporter is None or rapporter.empty or "Reported EPS" not in rapporter.columns:
        return pd.DataFrame()
    c = df["Close"]
    ic = index_df["Close"] if index_df is not None and len(index_df) else None
    rader = []
    klara = rapporter.dropna(subset=["Reported EPS"]).sort_index(ascending=False).iloc[:antal]
    for dt_, r in klara.iterrows():
        dag = _naiv_dag(dt_)
        i = int(c.index.searchsorted(dag))  # första handelsdag på eller efter rapportdagen
        if i < 22 or i + 1 >= len(c):
            continue
        fore, efter = c.iloc[i - 1], c.iloc[i + 1]  # rapporter släpps ofta före öppning eller efter stängning
        reak = float(efter / fore - 1)
        if ic is not None:
            a, b = ic.asof(c.index[i - 1]), ic.asof(c.index[i + 1])
            if a and b and a == a and b == b:
                reak -= float(b / a - 1)
        upp_fore = float(fore / c.iloc[i - 21] - 1)
        drift = float(c.iloc[min(i + 21, len(c) - 1)] / efter - 1) if i + 21 < len(c) else np.nan
        est, rep = r.get("EPS Estimate"), r.get("Reported EPS")
        overr = float(r["Surprise(%)"]) / 100 if "Surprise(%)" in r and pd.notna(r["Surprise(%)"]) else \
            (float(rep / est - 1) if est and pd.notna(est) and est != 0 else np.nan)
        if overr != overr:
            tolkning = "–"
        elif overr > 0.01 and reak < -0.01:
            tolkning = "Slog förväntningarna men kursen föll – det goda var redan inräknat"
        elif overr > 0.01 and reak > 0.01:
            tolkning = "Slog förväntningarna och kursen steg – inte fullt inräknat"
        elif overr < -0.01 and reak > 0.01:
            tolkning = "Missade men kursen steg – det dåliga var redan inräknat"
        elif overr < -0.01 and reak < -0.01:
            tolkning = "Missade och kursen föll – inte inräknat"
        else:
            tolkning = "Liten överraskning eller liten reaktion"
        rader.append({"datum": dag, "overraskning": overr, "upp_fore": upp_fore, "reaktion": reak, "drift": drift,
                      "tolkning": tolkning})
    return pd.DataFrame(rader)


def nyhetslista(nyheter, df, index_df=None, antal=10):
    """De senaste nyheterna från Yahoo med kursreaktionen samma dag (mot index om det finns)."""
    c = df["Close"]
    ic = index_df["Close"] if index_df is not None and len(index_df) else None
    ut = []
    for n in (nyheter or [])[:antal * 2]:
        inne = n.get("content", n) if isinstance(n, dict) else {}
        titel = inne.get("title") or n.get("title")
        tid = inne.get("pubDate") or inne.get("displayTime") or n.get("providerPublishTime")
        lank = (inne.get("canonicalUrl") or {}).get("url") if isinstance(inne.get("canonicalUrl"), dict) else n.get("link")
        kalla = (inne.get("provider") or {}).get("displayName") if isinstance(inne.get("provider"), dict) else n.get("publisher")
        if not titel or not tid:
            continue
        try:
            dag = _naiv_dag(pd.to_datetime(tid, unit="s") if isinstance(tid, (int, float)) else pd.to_datetime(tid))
        except Exception:
            continue
        i = int(c.index.searchsorted(dag))
        reak = None
        if 1 <= i < len(c):
            reak = float(c.iloc[i] / c.iloc[i - 1] - 1)
            if ic is not None:
                a, b = ic.asof(c.index[i - 1]), ic.asof(c.index[i])
                if a and b and a == a and b == b:
                    reak -= float(b / a - 1)
        ut.append({"datum": dag, "titel": titel, "kalla": kalla or "", "lank": lank or "", "reaktion": reak})
        if len(ut) >= antal:
            break
    return pd.DataFrame(ut)


def positiv_candle_serie(df: pd.DataFrame, fonster: int = 3) -> pd.Series:
    """True de dagar då en hammer eller bullish engulfing förekommit de senaste `fonster` dagarna (för backtest)."""
    o, h, l, c = (df[x] for x in ("Open", "High", "Low", "Close"))
    kropp = (c - o).abs()
    spann = (h - l).replace(0, np.nan)
    over = h - np.maximum(o, c)
    under = np.minimum(o, c) - l
    ned_fore = c.shift(1) < c.shift(5)
    hammer = (under >= 2 * kropp) & (over <= kropp * 0.5) & (kropp / spann > 0.1) & ned_fore
    engulf = (c > o) & (c.shift(1) < o.shift(1)) & (c >= o.shift(1)) & (o <= c.shift(1)) & ned_fore
    return (hammer | engulf).fillna(False).rolling(fonster).max().fillna(0).astype(bool)


MAKRO = {
    ("Stigande", "Fallande"): ("Återhämtning", "#0F766E",
        "Bästa läget för aktier. Cykliska bolag och tillväxtbolag brukar gå bäst. Normal eller hög risk i swing."),
    ("Stigande", "Stigande"): ("Överhettning", "#A16207",
        "Aktier kan fortsätta upp men räntorna stiger. Råvaror och energi brukar gå bra. Var försiktig med dyra tillväxtbolag."),
    ("Fallande", "Stigande"): ("Stagflation", "#C2410C",
        "Svårast för aktier. Håll mer kontanter, minska swing, föredra dagligvaror, hälsovård och bolag med prissättningsmakt."),
    ("Fallande", "Fallande"): ("Avmattning", "#A16207",
        "Räntorna faller. Defensiva bolag och kvalitetsbolag brukar klara sig bäst. Vänta på trendvändning innan mer risk."),
}
