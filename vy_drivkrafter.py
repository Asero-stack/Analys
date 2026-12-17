"""Gränssnittet för Drivkrafter – vad driver kursen?"""
import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

import drivkrafter as D
import sokruta
import vy_backtest as VB

FARG_KLASS = {"Ledande": "#0F766E", "Möjligen ledande": "#5FA89F", "Samtidig": "#1F4FE0",
              "Svag samtidig": "#8FA6EE", "Inget samband": "#9AA3B2"}
EGET = "Eget projekt"


@st.cache_data(ttl=3600, show_spinner=False)
def _serie(kod):
    return D.hamta_serie(kod)


@st.cache_data(ttl=3600, show_spinner=False)
def _flera(koder: tuple) -> dict:
    """Hämtar många serier på en gång (Yahoo i ett anrop, FRED och kvoter var för sig)."""
    ut = {}
    yahoo = [k for k in koder if "/" not in k and not k.upper().startswith("FRED:")]
    if yahoo:
        try:
            import yfinance as yf
            df = yf.download(yahoo, period="max", auto_adjust=True, progress=False, threads=True)["Close"]
            if isinstance(df, pd.Series):
                df = df.to_frame(yahoo[0])
            for k in yahoo:
                if k in df.columns:
                    s = D._naiv(df[k].dropna().copy())
                    if len(s):
                        ut[k] = s
        except Exception:
            pass
    for k in koder:
        if k not in ut:
            s = _serie(k)
            if s is not None and len(s):
                ut[k] = s
    return ut


@st.cache_data(ttl=86400, show_spinner=False)
def _info(ticker):
    try:
        import yfinance as yf
        i = yf.Ticker(ticker).info or {}
        return {"sector": i.get("sector", ""), "country": i.get("country", ""), "namn": i.get("shortName") or i.get("longName") or ""}
    except Exception:
        return {}


def _namn(kod):
    return f"{sokruta.flagga(kod)} {D.namn(kod)}" + (f" ({kod})" if D.namn(kod) != kod else "")


def _f(x, dec=2):
    return "–" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.{dec}f}".replace(".", ",").replace("-", "−")


# ---------- Tillstånd ----------

def _init():
    ss = st.session_state
    if "dk_mal" not in ss:
        ss["dk_mal"], ss["dk_vars"] = D.PROJEKT["Guld"][0], list(D.PROJEKT["Guld"][1])
        ss["dk_projekt"] = "Guld"


def _byt_projekt():
    p = st.session_state["dk_projekt"]
    if p in D.PROJEKT:
        st.session_state["dk_mal"], st.session_state["dk_vars"] = D.PROJEKT[p][0], list(D.PROJEKT[p][1])


def _lagg_till(kod):
    v = list(st.session_state.get("dk_vars", []))
    if kod and kod not in v:
        v.append(kod)
    st.session_state["dk_vars"] = v
    st.session_state["dk_projekt"] = EGET


def _satt_mal(kod):
    if kod:
        st.session_state["dk_mal"] = kod
        st.session_state["dk_projekt"] = EGET


# ---------- Diagram ----------

def _stapel_korr(df):
    d = df[["Variabel", "Samband samma period", "Klass"]].dropna().copy()
    d["etikett"] = d["Samband samma period"].map(_f)
    bas = alt.Chart(d).encode(y=alt.Y("Variabel:N", sort=None, title=None, axis=alt.Axis(labelLimit=260, labelFontSize=13)),
                              x=alt.X("Samband samma period:Q", title="Korrelation samma period (−1 till +1)",
                                      scale=alt.Scale(domain=[-1, 1])))
    ch = bas.mark_bar(cornerRadius=4, height=18).encode(
        color=alt.Color("Klass:N", scale=alt.Scale(domain=list(FARG_KLASS), range=list(FARG_KLASS.values())),
                        legend=alt.Legend(orient="bottom", title=None))) + \
        bas.mark_text(align="left", dx=6, fontSize=12).encode(text="etikett:N")
    noll = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color="#5B6577").encode(x="x:Q")
    st.altair_chart((ch + noll).properties(height=max(120, 34 * len(d))), width="stretch")


def _rullande(r, namn_x, namn_y, fonster, frekvens):
    rull = r.get("rullande")
    if rull is None or rull.empty:
        return
    d = rull.rename("korr").reset_index()
    d.columns = ["datum", "korr"]
    linje = alt.Chart(d).mark_line(color="#1F4FE0", strokeWidth=2).encode(
        x=alt.X("datum:T", title=None), y=alt.Y("korr:Q", title="Korrelation", scale=alt.Scale(domain=[-1, 1])),
        tooltip=[alt.Tooltip("datum:T", title="Datum"), alt.Tooltip("korr:Q", format=".2f", title="Korrelation")])
    noll = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color="#5B6577").encode(y="y:Q")
    delning = alt.Chart(pd.DataFrame({"x": [r["delning"]]})).mark_rule(color="#B23A0A", strokeDash=[6, 4]).encode(x="x:T")
    enhet = "veckor" if frekvens == "W" else "dagar"
    st.markdown(f"**Förändras sambandet över tid?** Rullande korrelation, {fonster} {enhet}. "
                "Den streckade linjen visar var testperioden börjar.")
    st.altair_chart((linje + noll + delning).properties(height=240), width="stretch")


def _ledtider(r, namn_x, namn_y, frekvens):
    rader = [{"ledtid": k, "korr": c, "vem": f"{namn_x} först"} for k, c in r.get("ledtider", []) if c is not None]
    rader += [{"ledtid": k, "korr": c, "vem": f"{namn_y} först"} for k, c in r.get("eftersl", []) if c is not None]
    if not rader:
        return
    d = pd.DataFrame(rader)
    grans = 3 / np.sqrt(max(r.get("n", 1), 1))
    enhet = "veckor" if frekvens == "W" else "dagar"
    ch = alt.Chart(d).mark_bar(size=12).encode(
        x=alt.X("ledtid:O", title=f"Ledtid i {enhet} (positiv = {namn_x} rör sig först)"),
        y=alt.Y("korr:Q", title="Korrelation"),
        color=alt.Color("vem:N", scale=alt.Scale(range=["#1F4FE0", "#9AA3B2"]), legend=alt.Legend(orient="bottom", title=None)),
        tooltip=[alt.Tooltip("ledtid:O", title="Ledtid"), alt.Tooltip("korr:Q", format=".3f", title="Korrelation")])
    linjer = alt.Chart(pd.DataFrame({"y": [grans, -grans]})).mark_rule(color="#B23A0A", strokeDash=[4, 4]).encode(y="y:Q")
    st.markdown(f"**Föregår variabeln kursen?** Staplar utanför de streckade linjerna (±{_f(grans)}, motsvarar t-värde 3) "
                "är starka nog att vara intressanta trots många tester.")
    st.altair_chart((ch + linjer).properties(height=240), width="stretch")


# ---------- Vyn ----------

def visa():
    _init()
    ss = st.session_state
    st.title("Drivkrafter – vad driver kursen?")
    st.caption("Undersök vilka variabler som hänger ihop med en aktie, råvara, kryptovaluta eller ett index: vilken som har störst "
               "informationsvärde, om sambandet förändras över tid och om någon variabel tenderar att röra sig före kursen. "
               "Allt testas på data som inte användes när modellen togs fram.")

    # 1. Tillgång
    st.subheader("1. Vad vill du undersöka?")
    c1, c2 = st.columns([1, 2])
    with c2:  # sökrutan läses först så att projektvalet kan uppdateras innan det ritas
        vald = sokruta.valj_aktie("dk_sok_mal", "Byt tillgång – sök aktie, råvara, index eller krypto", alla_typer=True)
        if vald and vald != ss.get("dk_sok_mal_senast"):
            ss["dk_sok_mal_senast"] = vald
            _satt_mal(vald)
    c1.selectbox("Färdigt projekt (exempel)", [EGET] + list(D.PROJEKT), key="dk_projekt", on_change=_byt_projekt,
                 help="Exemplen är bara förslag. Välj Eget projekt, eller ändra fritt tillgång och variabler nedan.")
    mal = ss["dk_mal"]
    info = _info(mal) if not (mal.startswith("^") or mal.endswith("=F") or mal.endswith("-USD")) else {}
    namn_y = info.get("namn") or D.namn(mal)
    st.markdown(f"Tillgång: **{sokruta.flagga(mal)} {namn_y}** ({mal})")

    # 2. Variabler
    st.subheader("2. Vilka variabler ska testas?")
    alternativ = list(dict.fromkeys(list(D.NAMN) + ss.get("dk_vars", [])))
    try:
        st.multiselect("Variabler – ta bort med ×, välj fler i listan eller skriv en egen kod och tryck Enter",
                       alternativ, key="dk_vars", format_func=_namn, accept_new_options=True)
    except TypeError:
        st.multiselect("Variabler", alternativ, key="dk_vars", format_func=_namn)
    c1, c2 = st.columns([3, 1])
    with c1:
        ny = sokruta.valj_aktie("dk_sok_var", "Sök en variabel att lägga till", alla_typer=True)
    c2.button("Lägg till", on_click=_lagg_till, args=(ny,), disabled=not ny, width="stretch")
    with st.expander("Hur lägger jag till egna variabler?"):
        st.markdown(
            "- **Yahoo-ticker:** skriv koden direkt, t.ex. `HG=F` (koppar), `^OMX` (OMXS30), `NOK=X` (USD/NOK), `XLE` (energisektorn).\n"
            "- **FRED-serie (amerikanska centralbanken i S:t Louis):** skriv `FRED:` följt av koden, t.ex. `FRED:DFII10` (realränta), "
            "`FRED:WALCL` (Feds balansräkning), `FRED:T10Y2Y` (räntekurvan), `FRED:UNRATE` (arbetslöshet). Sök koder på fred.stlouisfed.org.\n"
            "- **Kvot mellan två serier:** skriv `A/B`, t.ex. `HG=F/GC=F` (koppar/guld, en konjunkturmätare) eller `GC=F/SI=F`.\n"
            "- Räntor och spreadar räknas i förändring i procentenheter, allt annat i procentuell förändring.")

    # 3. Programmets förslag
    st.subheader("3. Programmets förslag")
    forslag = D.regelforslag(mal, info, ss.get("dk_vars", []))
    if forslag:
        st.caption("Utifrån tillgångens typ" + (f", sektor ({info['sector']})" if info.get("sector") else "") +
                   (f" och land ({info['country']})" if info.get("country") else "") + ". Klicka för att lägga till.")
        kol = st.columns(4)
        for i, (kod, skal) in enumerate(forslag):
            with kol[i % 4]:
                st.button(f"+ {D.namn(kod)}", key=f"dk_f_{kod}", on_click=_lagg_till, args=(kod,), help=skal, width="stretch")
                st.caption(skal)
    nyckel_sok = f"dk_skan_{mal}"
    if st.button(f"🔍 Sök bland {len(D.KANDIDATER)} kandidater – låt programmet hitta fler samband"):
        kand = tuple(k for k in D.KANDIDATER if k != mal)
        with st.spinner("Hämtar och testar kandidaterna … (första gången tar det upp till en minut)"):
            y = _serie(mal)
            xs = _flera(kand)
            ss[nyckel_sok] = D.snabbrangordning(y, mal, xs) if y is not None and len(y) > 200 else pd.DataFrame()
    skan = ss.get(nyckel_sok)
    if skan is not None:
        if skan.empty:
            st.warning("Kunde inte testa kandidaterna – för lite data för tillgången.")
        else:
            ej = skan[~skan["kod"].isin(ss.get("dk_vars", []))]
            topp = pd.concat([ej[ej["_poang"] >= 3], ej.sort_values("_abs", ascending=False)]).drop_duplicates("kod").head(8)
            st.markdown("**Mest lovande kandidater** som du inte redan testar – sorterade efter tecken på ledning och sedan samband:")
            kol = st.columns(4)
            for i, (_, r) in enumerate(topp.iterrows()):
                with kol[i % 4]:
                    st.button(f"+ {r['Variabel']}", key=f"dk_s_{r['kod']}", on_click=_lagg_till, args=(r["kod"],), width="stretch")
                    st.caption(f"{r['Klass']} · korr {_f(r['Samband samma period'])} · prognos-R² {_f(r['Prognos R² test'], 3)}")
            st.caption(f"Obs: {len(skan)} kandidater testades. Ju fler du provar, desto fler slumpträffar – lita mest på dem "
                       "som är logiska och klarar testperioden.")

    # 4. Inställningar
    st.subheader("4. Inställningar")
    c1, c2, c3 = st.columns(3)
    frek = c1.radio("Frekvens", ["W", "D"], format_func=lambda x: "Vecka (rekommenderas)" if x == "W" else "Dag",
                    horizontal=True, key="dk_frek",
                    help="Veckodata minskar problemet med att marknader stänger vid olika tider.")
    ar = c2.select_slider("Historik", [3, 5, 10, 15, 20], value=10, format_func=lambda x: f"{x} år", key="dk_ar")
    max_lag = c3.number_input("Längsta ledtid att testa", 1, 60, 12 if frek == "W" else 20, key=f"dk_lag_{frek}",
                              help="I veckor eller dagar beroende på frekvens.")

    variabler = [v for v in ss.get("dk_vars", []) if v and v != mal]
    nyckel = (mal, tuple(variabler), frek, ar, int(max_lag))
    if st.button("Kör analysen", type="primary", disabled=not variabler):
        ss["dk_kor"] = nyckel
        ss.setdefault("dk_provade", set()).update((mal, v) for v in variabler)
    if not variabler:
        st.info("Lägg till minst en variabel.")
        return
    if ss.get("dk_kor") != nyckel:
        st.info("Klicka på Kör analysen.")
        return

    with st.spinner("Hämtar data och räknar …"):
        y = _serie(mal)
        xs = {v: _serie(v) for v in variabler}
        vix = _serie("^VIX")
    if y is None or len(y) < 200:
        st.error(f"Hittade för lite kursdata för {mal}.")
        return
    saknas = [v for v, s in xs.items() if s is None or len(s) < 100]
    if saknas:
        st.warning("Ingen data för: " + ", ".join(saknas) + ". Kontrollera koden (Yahoo-ticker, FRED:KOD eller A/B).")
    utfall = D.kor(y, mal, xs, frek, ar, int(max_lag), regim=vix)
    df = D.tabell(utfall)
    df = df[df["Klass"] != "För lite data"]
    if df.empty:
        st.error("Ingen variabel hade tillräckligt med gemensam data med tillgången.")
        return

    # Resultat
    st.subheader("Resultat")
    a = D.slutsats(utfall, namn_y)
    VB._slutsats(a)
    st.markdown("**Informationsvärde – hur starkt hänger varje variabel ihop med kursen samma period?**")
    _stapel_korr(df)

    visa_kol = ["Variabel", "Klass", "Samband samma period", "Förklarar (R²)", "Bästa ledtid", "Ledande korr. utv.",
                "Ledande korr. test", "Granger p (utv.)", "Prognos R² test", "Rätt riktning test", "Korr. utv.", "Korr. test",
                "Korr. oro", "Korr. lugn"]
    tal = {k: st.column_config.NumberColumn(format="%.2f") for k in visa_kol if k not in ("Variabel", "Klass", "Bästa ledtid")}
    tal["Granger p (utv.)"] = st.column_config.NumberColumn(format="%.3f")
    tal["Prognos R² test"] = st.column_config.NumberColumn(format="%.3f")
    tal["Förklarar (R²)"] = st.column_config.NumberColumn(format="percent")
    tal["Rätt riktning test"] = st.column_config.NumberColumn(format="percent")
    st.dataframe(df[visa_kol], hide_index=True, width="stretch", column_config=tal)
    with st.expander("Vad betyder kolumnerna?"):
        st.markdown(
            "- **Klass:** *Ledande* = förbättrade prognosen på testdata **och** klarade Granger-testet med skärpt gräns. "
            "*Möjligen ledande* = svagare tecken. *Samtidig* = rör sig med kursen samma period men ger ingen förvarning.\n"
            "- **Samband samma period:** korrelationen mellan förändringarna (−1 till +1). Negativ = rör sig åt motsatt håll.\n"
            "- **Förklarar (R²):** hur stor del av kursens rörelser som variabeln förklarar samma period.\n"
            "- **Bästa ledtid:** den fördröjning där variabeln hängde ihop starkast med kursens *senare* rörelse, vald i utvecklingsperioden.\n"
            "- **Ledande korr. utv./test:** korrelationen vid den ledtiden i utvecklingsperioden och i testperioden. "
            "Byter den tecken eller krymper mot noll var sambandet sannolikt slump.\n"
            "- **Granger p:** sannolikheten att variabelns historik *inte* hjälper till att förutsäga kursen. Lågt är bra; "
            f"gränsen skärps till {_f(0.05 / max(len(df), 1), 3)} eftersom flera variabler testas.\n"
            "- **Prognos R² test:** över 0 betyder att variabeln förutsade bättre än att bara gissa historiskt snitt, "
            "på data som inte användes när modellen togs fram. Även 0,01 är ovanligt bra för finansiell data.\n"
            "- **Rätt riktning test:** hur ofta prognosen fick upp eller ner rätt i testperioden.\n"
            "- **Korr. utv./test:** sambandet samma period tidigare och senare – visar om det förändrats.\n"
            "- **Korr. oro/lugn:** sambandet när VIX var över respektive under sitt mittvärde.")

    st.markdown("### Detaljer för en variabel")
    val = st.selectbox("Välj variabel", list(df["kod"]), format_func=_namn, key="dk_detalj")
    r = utfall["res"][val]
    m = st.columns(4)
    m[0].metric("Samband samma period", _f(r.get("korr")))
    m[1].metric("Bästa ledtid", df.loc[df["kod"] == val, "Bästa ledtid"].iloc[0])
    oos = r.get("oos") or {}
    m[2].metric("Prognos R² (test)", _f(oos.get("r2"), 3))
    m[3].metric("Rätt riktning (test)", _f((oos.get("traff") or 0) * 100, 0) + " %" if oos.get("traff") is not None else "–",
                delta=(f"{_f(((oos.get('traff') or 0) - (oos.get('traff_bas') or 0)) * 100, 0)} p.e. mot att gissa snitt"
                       if oos.get("traff_bas") is not None else None))
    _rullande(r, D.namn(val), namn_y, utfall["fonster"], frek)
    _ledtider(r, D.namn(val), namn_y, frek)
    if oos.get("regel") is not None:
        st.caption(f"Enkel regel i testperioden – äg bara när prognosen är positiv: {_f(oos['regel'] * 100, 1)} % "
                   f"(logaritmisk avkastning, utan courtage) mot köp och behåll {_f(oos['kop_behall'] * 100, 1)} %.")

    VB._analys(a)
    st.caption(f"Du har testat {len(ss.get('dk_provade', set()))} kombinationer av tillgång och variabel i den här sessionen. "
               "Ju fler, desto större risk att något ser bra ut av slump (Harvey, Liu & Zhu 2016).")
    st.caption("Forskning: Granger (1969) om ledande samband; Granger & Newbold (1974) om skensamband; Welch & Goyal (2008) och "
               "Campbell & Thompson (2008) om prognoser utanför urvalet; Erb & Harvey (2013) om guld och realräntor; "
               "McLean & Pontiff (2016) om att samband försvagas när de blir kända. Data: Yahoo Finance och FRED.")
