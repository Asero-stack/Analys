"""Gränssnittet för backtest av regelboken."""
import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

import backtest as B
import data
import sokruta

GRON, ROD, BLA, GRA = "#0F766E", "#C2410C", "#1F4FE0", "#9AA3B2"
FORVAL = {
    "^OMX": "OMXS30 (index)", "^GSPC": "S&P 500 (index)", "^NDX": "Nasdaq 100 (index)",
    "VOLV-B.ST": "Volvo B", "ATCO-A.ST": "Atlas Copco A", "INVE-B.ST": "Investor B", "ERIC-B.ST": "Ericsson B",
    "HM-B.ST": "H&M B", "AAPL": "Apple", "MSFT": "Microsoft",
}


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
    return f"{sokruta.flagga(t)} {FORVAL.get(t, t)}" if not t.startswith("^") else f"🌐 {FORVAL.get(t, t)}"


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


def visa():
    st.title("Backtest av regelboken")
    st.caption("Testar dina egna regler på historiska kurser. Varje test körs från ett nytt startdatum varje månad, "
               "på flera aktier och index – så att resultatet inte hänger på en enda lyckad period.")

    test = st.radio("Vilken regel vill du testa?",
                    ["GAV-principen: köp i steg vid stöd (regel 7)", "Säkra vinst vid +30 % (regel 4)"],
                    horizontal=True)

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
        vann = sam.loc["Hela perioden", "Andel där regeln vann"]
        diff = sam.loc["Hela perioden", "Medelskillnad"]
        st.subheader("Resultat")
        st.markdown(f"Att köpa i steg gav bättre resultat än att köpa allt direkt i **{_pct(vann, 0)}** av "
                    f"{len(res)} startdatum. I snitt blev det **{_pct(diff, 1, True)}** "
                    f"{'bättre' if diff > 0 else 'sämre'} efter {horisont} månader.")
        m = st.columns(4)
        m[0].metric("Steg 2 köptes", _pct(res["fylld_2"].mean(), 0))
        if res["fylld_3"].notna().any():
            m[1].metric("Steg 3 köptes", _pct(res["fylld_3"].mean(), 0))
        m[2].metric("Snittkurs mot startkurs", _pct(res["snittkurs_mot_start"].mean(), 1, True))
        m[3].metric("Pengar som aldrig investerades", _pct(res["oinvesterat"].mean(), 0),
                    help="Andel av kapitalet som låg kvar på kontot när köporderna aldrig nåddes.")
        _sammanfattning(sam, "allt direkt", "i steg", "direkt", "steg")
        _fordelning(res, "Steg minus allt direkt")
        st.markdown("**Per aktie/index**")
        per = res.groupby("ticker").agg(n=("skillnad", "size"), vann=("skillnad", lambda s: (s > 0).mean()),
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
        vann = sam.loc["Hela perioden", "Andel där regeln vann"]
        diff = sam.loc["Hela perioden", "Medelskillnad"]
        st.subheader("Resultat")
        st.markdown(f"Att sälja {_pct(andel, 0)} vid varje +{_pct(troskel, 0)} gav bättre slutresultat än att behålla "
                    f"allt i **{_pct(vann, 0)}** av {len(res)} startdatum. I snitt blev det **{_pct(diff, 1, True)}** "
                    f"{'bättre' if diff > 0 else 'sämre'} efter {horisont} månader.")
        m = st.columns(3)
        m[0].metric("Största nedgång, behålla", _pct(res["maxdd_behall"].mean(), 0))
        m[1].metric("Största nedgång, säkra", _pct(res["maxdd_sakra"].mean(), 0))
        m[2].metric("Försäljningar per startdatum", f"{res['antal_salj'].mean():.1f}".replace(".", ","))
        st.caption("Regeln kan ge lägre avkastning men mindre nedgångar – det är ett val mellan avkastning och trygghet, "
                   "inte nödvändigtvis rätt eller fel.")
        _sammanfattning(sam, "behålla", "säkra", "behall", "sakra")
        _fordelning(res, "Säkra minus behålla")
        st.caption("Så räknas det: köp på startdagen. Varje gång högsta kursen når +X % över förra försäljningsnivån "
                   "säljs en andel av det som finns kvar; pengarna ligger sedan kvar som kontanter utan ränta.")

    st.markdown("---")
    farg = "red" if provade > 10 else "orange" if provade > 3 else "green"
    st.markdown(f"**Kan resultatet vara slump?** Du har provat :{farg}[{provade} olika inställningar] i den här sessionen. "
                "Ju fler varianter man provar, desto troligare är det att den bästa bara hade tur (Harvey, Liu & Zhu 2016; "
                "Bailey m.fl. 2014). Lita mest på resultat som håller i testperioden och på de flesta aktierna.")
    st.caption("Historisk avkastning är ingen garanti för framtida avkastning. Utbildning och analysverktyg, inte "
               "finansiell rådgivning.")
