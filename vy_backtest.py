"""Gränssnittet för backtest av regelboken."""
import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

import html

import backtest as B
import bt_analys as A
import data
import sokruta

GRON, ROD, BLA, GRA = "#0F766E", "#C2410C", "#1F4FE0", "#9AA3B2"
FORVAL = {
    "^OMX": "OMXS30 (index)", "^GSPC": "S&P 500 (index)", "^NDX": "Nasdaq 100 (index)",
    "VOLV-B.ST": "Volvo B", "ATCO-A.ST": "Atlas Copco A", "INVE-B.ST": "Investor B", "ERIC-B.ST": "Ericsson B",
    "HM-B.ST": "H&M B", "AAPL": "Apple", "MSFT": "Microsoft",
    "GC=F": "Guld (termin)", "SI=F": "Silver (termin)", "CL=F": "Olja WTI (termin)", "BZ=F": "Olja Brent (termin)",
    "HG=F": "Koppar (termin)", "NG=F": "Naturgas (termin)", "GLD": "Guld-ETF (GLD)",
    "^GDAXI": "DAX (index)", "^FTSE": "FTSE 100 (index)", "NQ=F": "Nasdaq 100 (termin, NQ)",
    "BTC-USD": "Bitcoin", "ETH-USD": "Ethereum",
    "ESSITY-B.ST": "Essity B", "AXFO.ST": "Axfood", "AAK.ST": "AAK", "CLA-B.ST": "Cloetta B",
    "SCST.ST": "Scandi Standard", "MSON-B.ST": "Midsona B", "DUNI.ST": "Duni", "HUMBLE.ST": "Humble Group",
}
DAGLIGVAROR = ["ESSITY-B.ST", "AXFO.ST", "AAK.ST", "CLA-B.ST", "SCST.ST", "MSON-B.ST", "DUNI.ST", "HUMBLE.ST"]
SNABBVAL = {
    "OMXS30-bolag": None,  # fylls med B.OMXS30
    "Dagligvaror Sverige": DAGLIGVAROR,
    "Råvaror (guld, silver, olja, koppar)": ["GC=F", "SI=F", "CL=F", "HG=F"],
    "Bara guld": ["GC=F", "GLD"],
    "Index": ["^OMX", "^GSPC", "^NDX", "^GDAXI", "^FTSE"],
    "Krypto": ["BTC-USD", "ETH-USD"],
}
JAMFOR = {"OMXS30": "^OMX", "S&P 500": "^GSPC", "Nasdaq 100": "^NDX", "Ingen jämförelse med index": None}


def _pct(x, dec=1, sign=False):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "–"
    s = f"{x * 100:.{dec}f} %".replace(".", ",").replace("-", "−")
    return "+" + s if sign and x > 0 else s


def _historik_direkt(ticker):
    """Reserv om data.py är en äldre version utan kurs_historik."""
    import yfinance as yf
    try:
        hist = yf.Ticker(ticker).history(period="max", auto_adjust=True)
    except Exception:
        return pd.DataFrame()
    if hist is None or hist.empty:
        return pd.DataFrame()
    hist = hist[["Open", "High", "Low", "Close"]].dropna()
    idx = pd.DatetimeIndex(hist.index)
    hist.index = (idx.tz_localize(None) if idx.tz is not None else idx).normalize()
    return hist[~hist.index.duplicated(keep="last")]


@st.cache_data(ttl=3600, show_spinner=False)
def _kurser(ticker):
    hamta = getattr(data, "kurs_historik", None) or _historik_direkt
    return hamta(ticker)


def _namn(t):
    return f"{sokruta.flagga(t)} {FORVAL.get(t, t)}"


def _forsok_raknare(nyckel):
    """Räknar hur många olika inställningar som provats – ju fler, desto större risk för tur."""
    provade = st.session_state.setdefault("bt_provade", set())
    provade.add(nyckel)
    return len(provade)


def _fordelning(res, rubrik):
    df = res[["skillnad", "period"]].copy()
    df["skillnad"] = df["skillnad"] * 100
    ch = alt.Chart(df).mark_bar(opacity=0.85).encode(
        x=alt.X("skillnad:Q", bin=alt.Bin(maxbins=40), title=f"{rubrik} (procentenheter)"),
        y=alt.Y("count():Q", title="Antal startdatum"),
        color=alt.Color("period:N", scale=alt.Scale(domain=["Utvecklingsperiod", "Testperiod"], range=[GRA, BLA]),
                        legend=alt.Legend(title=None, orient="bottom")))
    noll = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color=ROD, strokeWidth=2).encode(x="x:Q")
    st.altair_chart((ch + noll).properties(height=240), width="stretch")
    st.caption("Staplar till höger om den röda linjen = regeln gav bättre resultat för det startdatumet.")


def _sammanfattning(sam, a_namn, b_namn, a_kol, b_kol):
    vis = pd.DataFrame({
        "Period": sam.index,
        "Antal startdatum": sam["Antal fönster"].astype(int),
        "Regeln bättre": sam["Andel där regeln vann"].map(lambda x: _pct(x, 0)),
        f"Snitt {a_namn}": sam[a_kol].map(lambda x: _pct(x, 1, True)),
        f"Snitt {b_namn}": sam[b_kol].map(lambda x: _pct(x, 1, True)),
        "Snittskillnad": sam["Medelskillnad"].map(lambda x: _pct(x, 1, True)),
        "Medianskillnad": sam["Medianskillnad"].map(lambda x: _pct(x, 1, True)),
    })
    st.dataframe(vis, hide_index=True, width="stretch")
    if {"Utvecklingsperiod", "Testperiod"} <= set(sam.index):
        u, t = sam.loc["Utvecklingsperiod", "Medelskillnad"], sam.loc["Testperiod", "Medelskillnad"]
        if np.sign(u) != np.sign(t) and abs(u) > 0.005:
            st.warning("Resultatet byter riktning i testperioden. Regeln har alltså inte fungerat stabilt över tid – "
                       "lita inte på resultatet från utvecklingsperioden.")


def _exempel_gav(kurser, res):
    st.markdown("**Exempel: ett enskilt startdatum**")
    k = st.columns([1, 2])
    tick = k[0].selectbox("Aktie/index", sorted(res["ticker"].unique()), format_func=_namn, key="bt_ex_t")
    sub = res[res["ticker"] == tick].reset_index(drop=True)
    if sub.empty:
        return
    i = k[1].select_slider("Startdatum", options=list(range(len(sub))), value=len(sub) - 1,
                           format_func=lambda j: f"{sub.loc[j, 'start']:%Y-%m-%d}", key="bt_ex_i")
    r = sub.loc[i]
    df = kurser[tick]
    slut = r["start"] + pd.DateOffset(months=st.session_state.get("bt_h", 12))
    d = df.loc[r["start"] - pd.DateOffset(months=6):slut, ["Close"]].reset_index()
    d.columns = ["datum", "kurs"]
    linjer = pd.DataFrame({"niva": r["nivaer"], "namn": [f"Stöd {j + 1}" for j in range(len(r["nivaer"]))]})
    bas = alt.Chart(d).mark_line(color="#0E1726").encode(x=alt.X("datum:T", title=None),
                                                       y=alt.Y("kurs:Q", title=None, scale=alt.Scale(zero=False)))
    stod = alt.Chart(linjer).mark_rule(strokeDash=[6, 4], color=GRON).encode(y="niva:Q", tooltip=["namn", "niva"])
    start = alt.Chart(pd.DataFrame({"x": [r["start"]]})).mark_rule(color=BLA).encode(x="x:T")
    st.altair_chart((bas + stod + start).properties(height=260), width="stretch")
    fyll = ["köpt" if f else "ej nådd" for f in [r["fylld_2"], r["fylld_3"]]]
    st.caption(f"Blå linje = start. Gröna streckade = stödnivåerna där köporder 2 och 3 låg ({fyll[0]}, {fyll[1]}). "
               f"Efter horisonten: allt direkt {_pct(r['direkt'], 1, True)}, i steg {_pct(r['steg'], 1, True)}. "
               f"Snittkursen blev {_pct(r['snittkurs_mot_start'], 1, True)} jämfört med startkursen.")


FARGER = {"gron": (GRON, "#E6F4F1"), "rod": (ROD, "#FDEEE6"), "gul": ("#A16207", "#FDF6E3")}
IKON = {"bra": "✅", "varning": "⚠️", "neutral": "➖"}


def _slutsats(a):
    f, bg = FARGER[a["farg"]]
    st.markdown(
        f"<div style='border:1px solid {f};background:{bg};border-radius:16px;padding:22px 24px;margin:6px 0 18px'>"
        f"<div style='display:inline-block;background:{f};color:#FFFFFF;font-weight:700;font-size:13px;letter-spacing:.05em;"
        f"padding:4px 12px;border-radius:999px'>SLUTSATS · {html.escape(a['dom'].upper())}</div>"
        f"<div style='font-size:25px;font-weight:800;color:#0E1726;margin:12px 0 8px;line-height:1.25'>{html.escape(a['rubrik'])}</div>"
        f"<div style='font-size:16px;line-height:1.5;color:#303B4F'>{html.escape(a['ingress'])}</div></div>",
        unsafe_allow_html=True)


def _staplar(df, titel):
    df = df.copy()
    df["etikett"] = df["varde"].map(lambda x: _pct(x, 1, True))
    bas = alt.Chart(df).encode(x=alt.X("strategi:N", title=None, sort=None, axis=alt.Axis(labelAngle=0, labelFontSize=13)),
                               y=alt.Y("varde:Q", title=None, axis=alt.Axis(format="%")))
    ch = bas.mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, size=70).encode(
        color=alt.Color("strategi:N", scale=alt.Scale(range=[GRA, BLA]), legend=None)) + \
        bas.mark_text(dy=-10, fontSize=15, fontWeight="bold").encode(text="etikett:N")
    st.markdown(f"**{titel}**")
    st.altair_chart(ch.properties(height=230), width="stretch")


def _analys(a):
    st.markdown("### Analys")
    st.markdown("#### Varför blev det så?")
    for t in a["varfor"]:
        st.markdown(f"- {t}")
    st.markdown("#### Hur pålitligt är resultatet?")
    for ton, t in a["palitlighet"]:
        st.markdown(f"{IKON[ton]} {t}")
    st.markdown("#### Det här visar testet inte")
    for t in a["inte"]:
        st.markdown(f"- {t}")
    st.markdown("#### Vad du kan göra")
    for i, t in enumerate(a["gora"], 1):
        st.markdown(f"{i}. {t}")
    st.caption("Analysen skrivs automatiskt utifrån siffrorna med fasta tumregler – läs den som ett stöd, inte som ett facit.")


def visa():
    st.title("Backtest av regelboken")
    st.caption("Testar dina egna regler på historiska kurser. Varje test körs från ett nytt startdatum varje månad, "
               "på flera aktier och index – så att resultatet inte hänger på en enda lyckad period.")

    test = st.radio("Vilken regel vill du testa?",
                    ["GAV-principen: köp i steg vid stöd (regel 7)", "Säkra vinst vid +30 % (regel 4)",
                     "Ny 100-dagars högsta efter lång tystnad (aktier, guld, index …)",
                     "Trendfilter: 200-dagars medelvärde", "Swing på stöd och motstånd med stop-loss",
                     "Torrt krut: reserv som köper vid börsfall", "Kombinationstest: vad tillför varje filter?"],
                    horizontal=True)
    if test.startswith("Kombinationstest"):
        _visa_kombination()
        return
    if test.startswith("Ny 100"):
        _visa_hogsta()
        return
    if test.startswith("Trendfilter"):
        _visa_trend()
        return
    if test.startswith("Swing"):
        _visa_swing()
        return
    if test.startswith("Torrt krut"):
        _visa_krut()
        return

    st.markdown("**Aktier och index att testa på**")
    valda = st.session_state.setdefault("bt_valda", ["^OMX", "^GSPC", "^NDX", "VOLV-B.ST", "ATCO-A.ST", "INVE-B.ST"])
    alla = list(dict.fromkeys(list(FORVAL) + valda))
    valda = st.multiselect("Valda", alla, default=valda, format_func=_namn, label_visibility="collapsed")
    st.session_state["bt_valda"] = valda
    ny = sokruta.valj_aktie(f"bt_sok_{st.session_state.get('bt_n', 0)}", "Lägg till fler", "Sök bolag att lägga till …")
    if ny and ny not in valda:
        st.session_state["bt_valda"] = valda + [ny]
        st.session_state["bt_n"] = st.session_state.get("bt_n", 0) + 1
        st.rerun()
    st.caption("Index har ingen överlevnadsbias. Enskilda aktier väljs med facit i hand – bolag som gått dåligt "
               "eller försvunnit saknas – så resultat på dem blir något för optimistiska.")

    k = st.columns(3)
    start_ar = k[0].number_input("Testa från år", 1995, 2022, 2005)
    courtage = k[1].number_input("Courtage + spread per affär (%)", 0.0, 2.0, 0.25, 0.05) / 100

    if test.startswith("GAV"):
        horisont = k[2].number_input("Utvärdera efter (månader)", 3, 60, 12)
        st.session_state["bt_h"] = horisont
        k2 = st.columns(3)
        vikt_txt = k2[0].text_input("Fördelning av köpen (%)", "40, 30, 30",
                                    help="Första delen köps direkt, resten som köporder på stöd 1 och stöd 2.")
        kopf = k2[1].number_input("Köporderna gäller i (månader)", 1, 24, 6)
        try:
            vikter = [float(x) / 100 for x in vikt_txt.replace(";", ",").split(",") if x.strip()]
            assert 2 <= len(vikter) <= 3 and abs(sum(vikter) - 1) < 0.01
        except Exception:
            st.error("Fördelningen ska vara 2 eller 3 tal som summerar till 100, t.ex. 40, 30, 30.")
            return
        nyckel = ("gav", tuple(valda), start_ar, courtage, horisont, tuple(vikter), kopf)
    else:
        horisont = k[2].number_input("Utvärdera efter (månader)", 6, 120, 36)
        k2 = st.columns(3)
        troskel = k2[0].number_input("Sälj när kursen stigit (%)", 5, 200, 30) / 100
        andel = k2[1].number_input("Andel som säljs varje gång (%)", 5, 100, 25) / 100
        nyckel = ("sakra", tuple(valda), start_ar, courtage, horisont, troskel, andel)

    if st.button("Kör backtest", type="primary"):
        st.session_state["bt_kor"] = nyckel
    if st.session_state.get("bt_kor") != nyckel:
        st.info("Välj inställningar och klicka på Kör backtest.")
        return
    if not valda:
        st.warning("Välj minst en aktie eller ett index.")
        return

    with st.spinner("Hämtar kurshistorik och kör testet …"):
        kurser = {t: _kurser(t) for t in valda}
    saknas = [t for t, df in kurser.items() if df is None or len(df) < 400]
    if saknas:
        st.warning("För lite kurshistorik för: " + ", ".join(saknas))
    provade = _forsok_raknare(nyckel)

    if test.startswith("GAV"):
        res = B.dela_perioder(B.kor_gav(kurser, start_ar, vikter, kopf, horisont, courtage))
        if res.empty:
            st.error("Inga startdatum att testa. Välj ett tidigare startår eller en kortare horisont.")
            return
        sam = B.sammanfatta(res, "direkt", "steg")
        an = A.gav(res, sam, horisont, vikter, provade)
        h = sam.loc["Hela perioden"]
        _slutsats(an)
        k = st.columns([1.2, 1])
        with k[0]:
            _staplar(pd.DataFrame({"grupp": ["Snittavkastning"] * 2, "strategi": ["Allt direkt", "I steg"],
                                   "varde": [h["direkt"], h["steg"]]}), f"Snittavkastning efter {horisont} månader")
        with k[1]:
            m = st.columns(2)
            m[0].metric("Steg bättre", _pct(h["Andel där regeln vann"], 0), help="Andel startdatum där köp i steg gav bäst resultat.")
            m[1].metric("Pengar aldrig investerade", _pct(res["oinvesterat"].mean(), 0),
                        help="Andel av kapitalet som låg kvar på kontot när köporderna aldrig nåddes.")
            m = st.columns(2)
            m[0].metric("Steg 2 köptes", _pct(res["fylld_2"].mean(), 0))
            m[1].metric("Snittkurs mot start", _pct(res["snittkurs_mot_start"].mean(), 1, True),
                        help="Hur mycket lägre (minus) snittkursen blev jämfört med kursen på startdagen.")
        _analys(an)
        with st.expander("Detaljer: tabeller, fördelning och exempel"):
            _sammanfattning(sam, "allt direkt", "i steg", "direkt", "steg")
            _fordelning(res, "Steg minus allt direkt")
            st.markdown("**Per aktie/index**")
            per = res.groupby("ticker").agg(n=("skillnad", "size"), vann=("skillnad", lambda x: (x > 0).mean()),
                                            diff=("skillnad", "mean"), f2=("fylld_2", "mean")).reset_index()
            per["ticker"] = per["ticker"].map(_namn)
            per = per.rename(columns={"ticker": "Aktie/index", "n": "Startdatum", "vann": "Steg bättre",
                                      "diff": "Snittskillnad", "f2": "Steg 2 köptes"})
            for kol in ("Steg bättre", "Steg 2 köptes"):
                per[kol] = per[kol].map(lambda x: _pct(x, 0))
            per["Snittskillnad"] = per["Snittskillnad"].map(lambda x: _pct(x, 1, True))
            st.dataframe(per, hide_index=True, width="stretch")
            _exempel_gav(kurser, res)
            st.caption("Så räknas det: del 1 köps till stängningskursen på startdagen. Del 2 och 3 läggs som köporder på de "
                       "två närmaste stödnivåerna under kursen – bottnar som var bekräftade senast på startdagen (lägsta kurs "
                       "inom ±10 handelsdagar under det senaste året). Saknas stöd används 5 % och 10 % under startkursen. "
                       "Köporder som inte nås ligger kvar som kontanter utan ränta.")
    else:
        res = B.dela_perioder(B.kor_sakra(kurser, start_ar, troskel, andel, horisont, courtage))
        if res.empty:
            st.error("Inga startdatum att testa. Välj ett tidigare startår eller en kortare horisont.")
            return
        sam = B.sammanfatta(res, "behall", "sakra")
        an = A.sakra(res, sam, horisont, troskel, andel, provade)
        h = sam.loc["Hela perioden"]
        _slutsats(an)
        k = st.columns(2)
        with k[0]:
            _staplar(pd.DataFrame({"grupp": ["Avkastning"] * 2, "strategi": ["Behålla allt", "Säkra vinst"],
                                   "varde": [h["behall"], h["sakra"]]}), f"Snittavkastning efter {horisont} månader")
        with k[1]:
            _staplar(pd.DataFrame({"grupp": ["Nedgång"] * 2, "strategi": ["Behålla allt", "Säkra vinst"],
                                   "varde": [res["maxdd_behall"].mean(), res["maxdd_sakra"].mean()]}),
                     "Största nedgång i snitt")
        m = st.columns(3)
        m[0].metric("Säkra bättre", _pct(h["Andel där regeln vann"], 0))
        m[1].metric("Försäljningar per startdatum", f"{res['antal_salj'].mean():.1f}".replace(".", ","))
        m[2].metric("Aldrig +" + _pct(troskel, 0), _pct((res["antal_salj"] == 0).mean(), 0),
                    help="Andel startdatum där kursen aldrig steg tillräckligt för att regeln skulle slå till.")
        _analys(an)
        with st.expander("Detaljer: tabeller och fördelning"):
            _sammanfattning(sam, "behålla", "säkra", "behall", "sakra")
            _fordelning(res, "Säkra minus behålla")
            st.caption("Så räknas det: köp på startdagen. Varje gång högsta kursen når +X % över förra försäljningsnivån "
                       "säljs en andel av det som finns kvar; pengarna ligger sedan kvar som kontanter utan ränta.")

    st.caption("Historisk avkastning är ingen garanti för framtida avkastning. Utbildning och analysverktyg, inte "
               "finansiell rådgivning.")


def _visa_hogsta():
    st.markdown("Köp **dagen efter att kursen slagit ny högsta på 100 dagar för första gången på 2 år**. Hur gick det sedan "
                "efter 1 vecka, 1 månad, 6 månader och 1 år – jämfört med hur tillgången normalt går och jämfört med index? "
                "Fungerar för aktier, råvaror som guld, index och krypto.")
    if "hg_valda" not in st.session_state:
        st.session_state["hg_valda"] = list(B.OMXS30)
    st.markdown("**Vad vill du testa på?**")
    knappar = st.columns(len(SNABBVAL))
    for kol, (namn, lista) in zip(knappar, SNABBVAL.items()):
        if kol.button(namn, width="stretch"):
            st.session_state["hg_valda"] = list(B.OMXS30) if lista is None else list(lista)
            st.session_state.pop("hg_multi", None)
            st.rerun()
    valda = st.session_state["hg_valda"]
    valda = st.multiselect("Valda", list(dict.fromkeys(valda + B.OMXS30 + list(FORVAL))), default=valda,
                           format_func=_namn, key="hg_multi", label_visibility="collapsed")
    st.session_state["hg_valda"] = valda
    ny = sokruta.valj_aktie(f"hg_sok_{st.session_state.get('hg_n', 0)}", "Lägg till valfri tillgång",
                            "Sök aktie, råvara, index eller krypto, t.ex. guld, silver, DAX …", alla_typer=True)
    if ny and ny not in valda:
        st.session_state["hg_valda"] = valda + [ny]
        st.session_state.pop("hg_multi", None)
        st.session_state["hg_n"] = st.session_state.get("hg_n", 0) + 1
        st.rerun()
    st.caption("Råvaror är terminer (=F) som rullas till nästa kontrakt, vilket kan ge små hopp i kursen. "
               "Guld-ETF:en GLD finns sedan 2004 och följer guldpriset utan sådana hopp. "
               "Dagligvaror Sverige = noterade bolag inom mat, dryck och hushållsprodukter som finns idag; "
               "avnoterade som ICA Gruppen och Swedish Match saknas.")
    k = st.columns(4)
    n = k[0].number_input("Ny högsta på (dagar)", 20, 500, 100, 10)
    tyst = k[1].number_input("För första gången på (år)", 0.5, 5.0, 2.0, 0.5)
    start_ar = k[2].number_input("Signaler från år", 1995, 2025, 2003)
    standard = "OMXS30" if all(t.endswith(".ST") for t in valda) else "S&P 500"
    jamfor = k[3].selectbox("Jämför med", list(JAMFOR), index=list(JAMFOR).index(standard))
    nyckel = ("hogsta", tuple(valda), n, tyst, start_ar, jamfor)
    if st.button("Kör backtest", type="primary"):
        st.session_state["bt_kor"] = nyckel
    if st.session_state.get("bt_kor") != nyckel:
        st.info("Klicka på Kör backtest. Första körningen hämtar 30 aktiers historik och tar en stund.")
        return
    with st.spinner("Hämtar kurshistorik för alla bolag …"):
        kurser = {t: _kurser(t) for t in valda}
        index_df = _kurser(JAMFOR[jamfor]) if JAMFOR[jamfor] else None
    saknas = [t for t, df in kurser.items() if df is None or len(df) < 400]
    if saknas:
        st.warning("För lite kurshistorik för: " + ", ".join(_namn(t) for t in saknas))
    provade = _forsok_raknare(nyckel)
    hand, normal = B.kor_hogsta(kurser, index_df, start_ar, n, tyst)
    if hand.empty:
        st.warning("Inga signaler hittades med de här inställningarna.")
        rader = []
        for t, df in kurser.items():
            if df is None or len(df) < 400:
                continue
            langst, antal = B.langsta_tystnad(df, n, start_ar)
            rader.append({"Tillgång": _namn(t), f"Nya {n}-dagars högsta sedan {start_ar}": antal,
                          "Längsta tystnad (år)": "–" if langst is None else str(round(langst, 1)).replace(".", ",")})
        if rader:
            st.markdown(f"**Därför blev det inga signaler:** kravet är att det ska ha gått minst "
                        f"{str(tyst).replace('.', ',')} år utan ny {n}-dagars högsta. Så här ser det ut:")
            st.dataframe(pd.DataFrame(rader), hide_index=True, width="stretch")
            st.markdown("Är *längsta tystnad* kortare än ditt krav har det aldrig hänt under perioden. Sänk kravet till "
                        "under den siffran, eller välj ett tidigare startår.")
        return
    sam = B.sammanfatta_hogsta(hand, normal)
    an = A.hogsta(sam, hand, n, tyst, provade, index_namn=jamfor if JAMFOR[jamfor] else None,
                  bara_omx=all(t in B.OMXS30 for t in valda))
    _slutsats(an)

    # Staplar: efter signal mot normalläge, per horisont
    d = pd.concat([pd.DataFrame({"Horisont": sam["Horisont"], "Typ": "Efter signal", "varde": sam["Snitt"]}),
                   pd.DataFrame({"Horisont": sam["Horisont"], "Typ": "Normalläge", "varde": sam["Normalläge"]})])
    d["etikett"] = d["varde"].map(lambda x: _pct(x, 1, True))
    bas = alt.Chart(d).encode(x=alt.X("Horisont:N", sort=list(B.HORISONTER), title=None, axis=alt.Axis(labelAngle=0, labelFontSize=13)),
                              xOffset=alt.XOffset("Typ:N", sort=["Normalläge", "Efter signal"]),
                              y=alt.Y("varde:Q", title=None, axis=alt.Axis(format="%")))
    ch = bas.mark_bar(cornerRadiusTopLeft=5, cornerRadiusTopRight=5).encode(
        color=alt.Color("Typ:N", scale=alt.Scale(domain=["Normalläge", "Efter signal"], range=[GRA, BLA]),
                        legend=alt.Legend(title=None, orient="bottom"))) + \
        bas.mark_text(dy=-9, fontWeight="bold").encode(text="etikett:N")
    st.markdown("**Snittavkastning efter signalen jämfört med normalläget**")
    st.altair_chart(ch.properties(height=280), width="stretch")
    st.caption("Normalläge = hur samma aktier i snitt gick från vilken dag som helst under samma period.")

    sista = sam.iloc[-1]
    m = st.columns(4)
    m[0].metric("Antal signaler", int(sam["Signaler"].max()))
    m[1].metric(f"Positiva efter {sista['Horisont']}", _pct(sista["Andel positiva"], 0))
    m[2].metric(f"Slog {jamfor if JAMFOR[jamfor] else 'index'} efter {sista['Horisont']}",
                _pct(sista["Slog index"], 0) if JAMFOR[jamfor] else "–")
    m[3].metric("Senaste signal", f"{hand['start'].max():%Y-%m-%d}")
    _analys(an)

    with st.expander("Detaljer: tabell, alla signaler och exempel"):
        vis = sam.copy()
        for kol in ("Snitt", "Median", "Normalläge", "Mot normalläge", "Mot index"):
            vis[kol] = vis[kol].map(lambda x: _pct(x, 1, True))
        for kol in ("Andel positiva", "Slog index"):
            vis[kol] = vis[kol].map(lambda x: _pct(x, 0))
        vis["t-värde"] = vis["t-värde"].map(lambda x: "–" if x != x else str(round(x, 1)).replace(".", ","))
        st.dataframe(vis, hide_index=True, width="stretch")
        lista = hand[["start", "ticker"] + list(B.HORISONTER)].sort_values("start", ascending=False).copy()
        lista["ticker"] = lista["ticker"].map(_namn)
        lista["start"] = lista["start"].dt.strftime("%Y-%m-%d")
        for kol in B.HORISONTER:
            lista[kol] = lista[kol].map(lambda x: _pct(x, 1, True))
        st.markdown("**Alla signaler**")
        st.dataframe(lista.rename(columns={"start": "Datum", "ticker": "Aktie"}), hide_index=True, width="stretch")
        st.markdown("**Exempel**")
        alt_val = [f"{r.start:%Y-%m-%d} · {r.ticker}" for r in hand.sort_values("start", ascending=False).itertuples()]
        val = st.selectbox("Välj signal", alt_val)
        dat, tick = val.split(" · ")
        df = kurser[tick]
        t0 = pd.Timestamp(dat)
        bit = df.loc[t0 - pd.Timedelta(days=int((tyst + 0.5) * 365)):t0 + pd.Timedelta(days=365), ["Close"]].copy()
        bit["Högsta 100 d"] = df["Close"].shift(1).rolling(n).max().reindex(bit.index)
        bit = bit.reset_index().melt("Date" if "Date" in bit.reset_index().columns else bit.reset_index().columns[0],
                                     var_name="Serie", value_name="Kurs")
        bit.columns = ["datum", "Serie", "Kurs"]
        lin = alt.Chart(bit).mark_line().encode(x=alt.X("datum:T", title=None),
                                                y=alt.Y("Kurs:Q", title=None, scale=alt.Scale(zero=False)),
                                                color=alt.Color("Serie:N", scale=alt.Scale(range=["#0E1726", GRA]),
                                                                legend=alt.Legend(title=None, orient="bottom")))
        mark = alt.Chart(pd.DataFrame({"x": [t0]})).mark_rule(color=BLA, strokeWidth=2).encode(x="x:T")
        st.altair_chart((lin + mark).properties(height=260), width="stretch")
        st.caption("Blå linje = signaldagen. Grå linje = högsta stängningskurs de senaste dagarna; signal när kursen bryter över den.")
        st.caption(f"Så räknas det: signal när stängningskursen överstiger högsta stängningen de senaste {n} dagarna, och "
                   f"aktien inte gjort det på {str(tyst).replace('.', ',')} år. Köp på nästa dags öppningskurs, avkastning "
                   "till stängningskursen efter 5, 21, 126 respektive 252 handelsdagar. Utdelningar ingår i aktiernas avkastning.")
    st.caption("Historisk avkastning är ingen garanti för framtida avkastning. Utbildning och analysverktyg, inte "
               "finansiell rådgivning.")


# ---------- Gemensamt val av tillgångar för de nya testen ----------

def _valj_tillgangar(nyckel, standard):
    if nyckel not in st.session_state:
        st.session_state[nyckel] = list(standard)
    st.markdown("**Vad vill du testa på?**")
    knappar = st.columns(len(SNABBVAL))
    for kol, (namn, lista) in zip(knappar, SNABBVAL.items()):
        if kol.button(namn, width="stretch", key=f"{nyckel}_{namn}"):
            st.session_state[nyckel] = list(B.OMXS30) if lista is None else list(lista)
            st.session_state.pop(f"{nyckel}_multi", None)
            st.rerun()
    valda = st.session_state[nyckel]
    valda = st.multiselect("Valda", list(dict.fromkeys(valda + list(FORVAL) + B.OMXS30)), default=valda,
                           format_func=_namn, key=f"{nyckel}_multi", label_visibility="collapsed")
    st.session_state[nyckel] = valda
    n = st.session_state.get(f"{nyckel}_n", 0)
    ny = sokruta.valj_aktie(f"{nyckel}_sok_{n}", "Lägg till valfri tillgång",
                            "Sök aktie, råvara, index eller krypto …", alla_typer=True)
    if ny and ny not in valda:
        st.session_state[nyckel] = valda + [ny]
        st.session_state.pop(f"{nyckel}_multi", None)
        st.session_state[f"{nyckel}_n"] = n + 1
        st.rerun()
    return valda


def _hamta(valda):
    with st.spinner("Hämtar kurshistorik …"):
        kurser = {t: _kurser(t) for t in valda}
    saknas = [t for t, df in kurser.items() if df is None or len(df) < 400]
    if saknas:
        st.warning("För lite kurshistorik för: " + ", ".join(_namn(t) for t in saknas))
    return kurser


def _kor_knapp(nyckel):
    if st.button("Kör backtest", type="primary"):
        st.session_state["bt_kor"] = nyckel
    if st.session_state.get("bt_kor") != nyckel:
        st.info("Välj inställningar och klicka på Kör backtest.")
        return False
    return True


def _fot():
    st.caption("Historisk avkastning är ingen garanti för framtida avkastning. Utbildning och analysverktyg, inte "
               "finansiell rådgivning.")


# ---------- D. Trendfilter ----------

def _visa_trend():
    st.markdown("Äg tillgången **bara när kursen ligger över sitt 200-dagars medelvärde** – annars ligger pengarna på "
                "kontot. Jämförs med att bara äga hela tiden.")
    valda = _valj_tillgangar("tr_valda", ["^OMX", "^GSPC", "^NDX", "^GDAXI"])
    k = st.columns(4)
    dagar = k[0].number_input("Medelvärde (dagar)", 20, 400, 200, 10)
    start_ar = k[1].number_input("Testa från år", 1990, 2022, 2000)
    courtage = k[2].number_input("Courtage + spread per byte (%)", 0.0, 2.0, 0.10, 0.05) / 100
    ranta = k[3].number_input("Ränta på kontanter (% per år)", 0.0, 10.0, 2.0, 0.5) / 100
    nyckel = ("trend", tuple(valda), dagar, start_ar, courtage, ranta)
    if not _kor_knapp(nyckel) or not valda:
        return
    kurser = _hamta(valda)
    provade = _forsok_raknare(nyckel)
    res, kurvor = B.kor_trend(kurser, start_ar, dagar, courtage, ranta)
    if res.empty:
        st.error("För lite data. Välj ett senare startår eller andra tillgångar.")
        return
    an = A.trend(res, dagar, provade)
    hela = res[res["period"] == "Hela perioden"]
    _slutsats(an)
    k = st.columns(2)
    with k[0]:
        _staplar(pd.DataFrame({"strategi": ["Bara äga", "Trendfilter"],
                               "varde": [hela["cagr_h"].mean(), hela["cagr_s"].mean()]}), "Årlig avkastning i snitt")
    with k[1]:
        _staplar(pd.DataFrame({"strategi": ["Bara äga", "Trendfilter"],
                               "varde": [hela["dd_h"].mean(), hela["dd_s"].mean()]}), "Största nedgång i snitt")
    m = st.columns(3)
    m[0].metric("Tid i marknaden", _pct(hela["tid"].mean(), 0))
    m[1].metric("Byten per tillgång", f"{hela['affarer'].mean():.0f}")
    m[2].metric("Sharpekvot, filter / äga", f"{hela['sharpe_s'].mean():.2f} / {hela['sharpe_h'].mean():.2f}".replace(".", ","),
                help="Avkastning per risk. Högre är bättre.")
    _analys(an)
    with st.expander("Detaljer: per tillgång och utvecklingskurva"):
        vis = res.copy()
        vis["ticker"] = vis["ticker"].map(_namn)
        for kol in ("cagr_s", "cagr_h"):
            vis[kol] = vis[kol].map(lambda x: _pct(x, 1, True))
        for kol in ("dd_s", "dd_h"):
            vis[kol] = vis[kol].map(lambda x: _pct(x, 0))
        vis = vis.rename(columns={"ticker": "Tillgång", "period": "Period", "cagr_s": "Årlig avk. filter",
                                  "cagr_h": "Årlig avk. äga", "dd_s": "Största nedgång filter", "dd_h": "Största nedgång äga"})
        st.dataframe(vis[["Tillgång", "Period", "Årlig avk. filter", "Årlig avk. äga", "Största nedgång filter",
                          "Största nedgång äga"]], hide_index=True, width="stretch")
        t = st.selectbox("Visa kurva för", list(kurvor), format_func=_namn)
        kv = kurvor[t]
        d = pd.DataFrame({"Trendfilter": kv["strategi"], "Bara äga": kv["behall"]})
        d.index.name = "datum"
        d = d.reset_index().melt("datum", var_name="Strategi", value_name="Värde")
        st.altair_chart(alt.Chart(d).mark_line().encode(
            x=alt.X("datum:T", title=None), y=alt.Y("Värde:Q", title="Värde av 1 krona", scale=alt.Scale(type="log")),
            color=alt.Color("Strategi:N", scale=alt.Scale(domain=["Bara äga", "Trendfilter"], range=[GRA, BLA]),
                            legend=alt.Legend(title=None, orient="bottom"))).properties(height=300), width="stretch")
        st.caption(f"Så räknas det: köpsignal när stängningskursen ligger över {dagar}-dagars medelvärdet, säljsignal när den "
                   "ligger under. Signalen gäller från nästa dag. Logaritmisk skala, så att lika stora procentuella rörelser "
                   "ser lika stora ut.")
    _fot()


# ---------- E. Swing ----------

def _visa_swing():
    st.markdown("**Köp när kursen studsar på ett stöd**, sätt **stop-loss strax under stödet** och **sälj vid nästa "
                "motstånd**. Varje affär jämförs med att bara äga aktien lika många dagar.")
    valda = _valj_tillgangar("sw_valda", list(B.OMXS30))
    k = st.columns(4)
    start_ar = k[0].number_input("Testa från år", 1995, 2022, 2005)
    narhet = k[1].number_input("Studs inom (%) från stödet", 0.5, 10.0, 2.0, 0.5) / 100
    stop = k[2].number_input("Stop-loss under stödet (%)", 0.5, 15.0, 2.0, 0.5) / 100
    courtage = k[3].number_input("Courtage + spread per affär (%)", 0.0, 2.0, 0.25, 0.05) / 100
    k2 = st.columns(4)
    max_dagar = k2[0].number_input("Sälj senast efter (dagar)", 5, 250, 60, 5)
    mal_reserv = k2[1].number_input("Mål om inget motstånd finns (%)", 2, 50, 10) / 100
    nyckel = ("swing", tuple(valda), start_ar, narhet, stop, courtage, max_dagar, mal_reserv)
    if not _kor_knapp(nyckel) or not valda:
        return
    kurser = _hamta(valda)
    provade = _forsok_raknare(nyckel)
    with st.spinner("Letar stöd och simulerar affärer …"):
        a = B.kor_swing(kurser, start_ar, narhet=narhet, stop_under=stop, mal_reserv=mal_reserv, max_dagar=max_dagar,
                        courtage=courtage)
    if a.empty:
        st.warning("Inga affärer hittades med de här inställningarna.")
        return
    s = B.sammanfatta_swing(a)
    an = A.swing(s, a, provade)
    _slutsats(an)
    k = st.columns([1.2, 1])
    with k[0]:
        _staplar(pd.DataFrame({"strategi": ["Bara äga lika länge", "Swingregeln"], "varde": [s["jfr"], s["snitt"]]}),
                 "Snittavkastning per affär")
    with k[1]:
        m = st.columns(2)
        m[0].metric("Antal affärer", s["antal"])
        m[1].metric("Vinnande affärer", _pct(s["traffsakerhet"], 0))
        m = st.columns(2)
        m[0].metric("Snittvinst / snittförlust", f"{_pct(s['snittvinst'], 1, True)} / {_pct(s['snittforlust'], 1, True)}")
        m[1].metric("Dagar per affär", f"{s['dagar']:.0f}")
    _analys(an)
    with st.expander("Detaljer: alla affärer och exempel"):
        per = a.groupby("ticker").agg(n=("avk", "size"), snitt=("avk", "mean"), vinn=("avk", lambda x: (x > 0).mean())).reset_index()
        per["ticker"] = per["ticker"].map(_namn)
        per["snitt"] = per["snitt"].map(lambda x: _pct(x, 1, True))
        per["vinn"] = per["vinn"].map(lambda x: _pct(x, 0))
        st.dataframe(per.rename(columns={"ticker": "Aktie", "n": "Affärer", "snitt": "Snitt per affär", "vinn": "Vinnande"}),
                     hide_index=True, width="stretch")
        lista = a.sort_values("start", ascending=False).copy()
        lista["Aktie"] = lista["ticker"].map(_namn)
        lista["Köp"] = lista["start"].dt.strftime("%Y-%m-%d")
        lista["Sälj"] = lista["datum_salj"].dt.strftime("%Y-%m-%d")
        lista["Resultat"] = lista["avk"].map(lambda x: _pct(x, 1, True))
        st.dataframe(lista[["Köp", "Aktie", "Sälj", "orsak", "Resultat", "dagar"]].rename(
            columns={"orsak": "Såld pga", "dagar": "Dagar"}), hide_index=True, width="stretch")
        val = st.selectbox("Visa en affär", list(range(min(len(lista), 300))),
                           format_func=lambda j: f"{lista.iloc[j]['Köp']} · {lista.iloc[j]['Aktie']} · {lista.iloc[j]['Resultat']}")
        r = lista.iloc[val]
        df = kurser[r["ticker"]]
        bit = df.loc[r["start"] - pd.Timedelta(days=120):r["datum_salj"] + pd.Timedelta(days=30), ["Close"]].reset_index()
        bit.columns = ["datum", "kurs"]
        nivaer = pd.DataFrame({"y": [r["stod"], r["stop"], r["mal"]], "namn": ["Stöd", "Stop-loss", "Mål (motstånd)"]})
        ch = (alt.Chart(bit).mark_line(color="#0E1726").encode(x=alt.X("datum:T", title=None),
                                                            y=alt.Y("kurs:Q", title=None, scale=alt.Scale(zero=False))) +
              alt.Chart(nivaer).mark_rule(strokeDash=[6, 4]).encode(
                  y="y:Q", color=alt.Color("namn:N", scale=alt.Scale(domain=["Stöd", "Stop-loss", "Mål (motstånd)"],
                                                                     range=[GRON, ROD, BLA]),
                                           legend=alt.Legend(title=None, orient="bottom"))) +
              alt.Chart(pd.DataFrame({"x": [r["start"], r["datum_salj"]]})).mark_rule(color=GRA).encode(x="x:T"))
        st.altair_chart(ch.properties(height=260), width="stretch")
        st.caption("Grå lodräta linjer = köp och sälj. Så räknas det: stöd = lägsta kurs inom ±10 dagar under det senaste året, "
                   "bekräftad före köpdagen. Signal när dagens lägsta kurs når stödet och dagen stänger över både stödet och "
                   "öppningskursen. Köp på nästa dags öppning. Nås stop-loss och mål samma dag räknas stop-loss (försiktigt).")
    _fot()


# ---------- F. Torrt krut ----------

def _visa_krut():
    st.markdown("Jämför att vara **fullt investerad** med att ha **en del i reserv** som köper när index fallit från toppen. "
                "När kursen gör ny topp byggs reserven upp igen.")
    valda = _valj_tillgangar("kr_valda", ["^OMX", "^GSPC", "^NDX"])
    k = st.columns(4)
    reserv = k[0].number_input("Reserv (%)", 5, 50, 20, 5) / 100
    niv_txt = k[1].text_input("Köp vid fall från toppen (%)", "10, 20")
    horisont = k[2].number_input("Utvärdera efter (år)", 1, 15, 5) * 12
    start_ar = k[3].number_input("Testa från år", 1990, 2020, 1995)
    k2 = st.columns(4)
    ranta = k2[0].number_input("Ränta på reserven (% per år)", 0.0, 10.0, 2.0, 0.5) / 100
    courtage = k2[1].number_input("Courtage + spread (%)", 0.0, 2.0, 0.10, 0.05) / 100
    try:
        nivaer = tuple(sorted(float(x) / 100 for x in niv_txt.replace(";", ",").split(",") if x.strip()))
        assert 1 <= len(nivaer) <= 4 and all(0 < n < 0.9 for n in nivaer)
    except Exception:
        st.error("Skriv 1–4 fallnivåer i procent, t.ex. 10, 20.")
        return
    nyckel = ("krut", tuple(valda), reserv, nivaer, horisont, start_ar, ranta, courtage)
    if not _kor_knapp(nyckel) or not valda:
        return
    kurser = _hamta(valda)
    provade = _forsok_raknare(nyckel)
    res = B.dela_perioder(B.kor_krut(kurser, start_ar, horisont, reserv, nivaer, ranta, courtage))
    if res.empty:
        st.error("Inga startdatum att testa. Välj ett tidigare startår eller en kortare horisont.")
        return
    sam = B.sammanfatta(res, "full", "krut")
    an = A.krut(res, sam, horisont, reserv, nivaer, ranta, provade)
    h = sam.loc["Hela perioden"]
    _slutsats(an)
    k = st.columns(2)
    with k[0]:
        _staplar(pd.DataFrame({"strategi": ["Fullt investerad", "Med reserv"], "varde": [h["full"], h["krut"]]}),
                 f"Snittavkastning efter {horisont // 12} år")
    with k[1]:
        _staplar(pd.DataFrame({"strategi": ["Fullt investerad", "Med reserv"],
                               "varde": [res["dd_full"].mean(), res["dd_krut"].mean()]}), "Största nedgång i snitt")
    m = st.columns(3)
    m[0].metric("Reserven bättre", _pct(h["Andel där regeln vann"], 0))
    m[1].metric("Köp från reserven per startdatum", f"{res['kop'].mean():.1f}".replace(".", ","))
    m[2].metric("Startdatum", len(res))
    _analys(an)
    with st.expander("Detaljer: tabeller och fördelning"):
        _sammanfattning(sam, "fullt investerad", "med reserv", "full", "krut")
        _fordelning(res, "Med reserv minus fullt investerad")
    _fot()


# ---------- G. Kombinationstest ----------

def _visa_kombination():
    st.markdown("Swingregeln (köp vid studs på stöd, stop-loss under stödet, sälj vid motstånd) körs **först utan filter**, "
                "sedan med **ett filter i taget** och sist med **alla**. Då ser du vad varje filter tillför.")
    valda = _valj_tillgangar("ko_valda", list(B.OMXS30))
    st.markdown("**Filter att testa**")
    f = st.columns(4)
    filt = {}
    if f[0].checkbox("Över SMA 200", True, key="ko_t"):
        filt["trend"] = True
    if f[1].checkbox("Inte rusat", True, key="ko_a"):
        filt["avst50"] = f[1].number_input("Högst över SMA 50 (%)", 1, 50, 15, key="ko_av") / 100
    if f[2].checkbox("RSI-svacka", True, key="ko_r"):
        filt["rsi"] = f[2].number_input("RSI under", 10, 90, 40, key="ko_rv")
    if f[3].checkbox("Positiv candle", True, key="ko_c"):
        filt["candle"] = True
    k = st.columns(3)
    start_ar = k[0].number_input("Testa från år", 1995, 2022, 2005, key="ko_ar")
    courtage = k[1].number_input("Courtage + spread per affär (%)", 0.0, 2.0, 0.25, 0.05, key="ko_ct") / 100
    stop = k[2].number_input("Stop-loss under stödet (%)", 0.5, 15.0, 2.0, 0.5, key="ko_st") / 100
    if not filt:
        st.info("Välj minst ett filter.")
        return
    nyckel = ("kombination", tuple(valda), tuple(sorted(filt.items())), start_ar, courtage, stop)
    if not _kor_knapp(nyckel) or not valda:
        return
    kurser = _hamta(valda)
    provade = _forsok_raknare(nyckel)
    with st.spinner("Kör swingregeln med varje filter …"):
        res, affarer = B.kor_kombination(kurser, start_ar, filt, stop_under=stop, courtage=courtage)
    if res.empty or res.iloc[0]["antal"] == 0:
        st.warning("Inga affärer hittades.")
        return
    an = A.kombination(res, provade)
    _slutsats(an)
    d = res[res["antal"] > 0][["Variant", "snitt"]].rename(columns={"Variant": "strategi", "snitt": "varde"})
    d["etikett"] = d["varde"].map(lambda x: _pct(x, 2, True))
    d["farg"] = np.where(d["varde"] >= 0, "plus", "minus")
    bas = alt.Chart(d).encode(y=alt.Y("strategi:N", sort=None, title=None, axis=alt.Axis(labelLimit=220)),
                              x=alt.X("varde:Q", title="Snitt per affär efter courtage", axis=alt.Axis(format="%")))
    st.altair_chart((bas.mark_bar(cornerRadiusEnd=4).encode(color=alt.Color("farg:N", scale=alt.Scale(
        domain=["plus", "minus"], range=[GRON, ROD]), legend=None)) +
        bas.mark_text(align="left", dx=6, fontWeight="bold").encode(text="etikett:N")).properties(height=40 * len(d) + 20),
        width="stretch")
    vis = pd.DataFrame({
        "Variant": res["Variant"], "Affärer": res["antal"].astype(int),
        "Snitt per affär": res["snitt"].map(lambda x: _pct(x, 2, True)),
        "Utvecklingsperiod": res["utv"].map(lambda x: _pct(x, 2, True)),
        "Testperiod": res["test"].map(lambda x: _pct(x, 2, True)),
        "Vinnande": res["traff"].map(lambda x: _pct(x, 0)),
        "Profitfaktor": res["pf"].map(lambda x: "–" if x != x else str(round(x, 2)).replace(".", ",")),
        "Bara äga lika länge": res["jfr"].map(lambda x: _pct(x, 2, True)),
    })
    st.dataframe(vis, hide_index=True, width="stretch")
    _analys(an)
    _fot()
