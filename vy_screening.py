"""Vyn Screening/filter."""
import html

import numpy as np
import pandas as pd
import streamlit as st

import backtest as B
import data
import indikatorer as I
import screening as S
import sokruta
import vardering as V

GRUPPER = {
    "OMXS30": list(B.OMXS30),
    "Dagligvaror Sverige": ["ESSITY-B.ST", "AXFO.ST", "AAK.ST", "CLA-B.ST", "SCST.ST", "MSON-B.ST", "DUNI.ST", "HUMBLE.ST"],
    "Stora USA-bolag": ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "BRK-B", "JPM", "V", "JNJ", "PG", "XOM", "KO", "PEP", "WMT"],
}


def _pct(x, dec=0, sign=False):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "–"
    s = f"{x * 100:.{dec}f} %".replace(".", ",").replace("-", "−")
    return "+" + s if sign and x > 0 else s


@st.cache_data(ttl=3600, show_spinner=False)
def _rad(ticker):
    hamta = getattr(data, "hamta_screening", None)
    if hamta is None:
        return {"ticker": ticker, "ok": False}
    return S.rad(hamta(ticker))


def _makro():
    with st.container(border=True):
        st.markdown("#### Läget i ekonomin")
        k = st.columns([1, 1, 2])
        tillv = k[0].selectbox("Tillväxt", ["Stigande", "Fallande"], key="makro_t",
                               help="Din bedömning, t.ex. utifrån BNP, inköpschefsindex (PMI) och arbetslöshet.")
        infl = k[1].selectbox("Inflation", ["Fallande", "Stigande"], key="makro_i",
                              help="Din bedömning, t.ex. utifrån KPIF och Riksbankens besked.")
        namn, farg, text = I.MAKRO[(tillv, infl)]
        k[2].markdown(f"<div style='border-left:5px solid {farg};padding:6px 12px'><b style='color:{farg};font-size:18px'>"
                      f"{html.escape(namn)}</b><br><span style='font-size:14px'>{html.escape(text)}</span></div>",
                      unsafe_allow_html=True)
        st.caption("Makron anger du själv – det finns ingen pålitlig gratisdata för svensk tillväxt och inflation. Indelningen i "
                   "fyra lägen är en tumregel från praktiken (\"investeringsklockan\"), inte ett exakt samband. Använd den för "
                   "att bestämma hur mycket risk du tar, inte vilken aktie du väljer.")
    return namn


def visa():
    st.title("Screening / filter")
    st.caption("Alla dina variabler för en hel lista aktier på en gång. Slå på de filter du vill använda – listan visar vilka "
               "bolag som klarar dem just nu.")
    regim = _makro()

    st.markdown("**Vilka aktier?**")
    if "sc_valda" not in st.session_state:
        st.session_state["sc_valda"] = list(GRUPPER["OMXS30"])
    knappar = st.columns(len(GRUPPER))
    for kol, (namn, lista) in zip(knappar, GRUPPER.items()):
        if kol.button(namn, width="stretch", key=f"sc_g_{namn}"):
            st.session_state["sc_valda"] = list(lista)
            st.session_state.pop("sc_multi", None)
            st.rerun()
    valda = st.multiselect("Valda", list(dict.fromkeys(st.session_state["sc_valda"] + sum(GRUPPER.values(), []))),
                           default=st.session_state["sc_valda"], key="sc_multi", label_visibility="collapsed",
                           format_func=lambda t: f"{sokruta.flagga(t)} {t}")
    st.session_state["sc_valda"] = valda
    n = st.session_state.get("sc_n", 0)
    ny = sokruta.valj_aktie(f"sc_sok_{n}", "Lägg till aktie")
    if ny and ny not in valda:
        st.session_state["sc_valda"] = valda + [ny]
        st.session_state.pop("sc_multi", None)
        st.session_state["sc_n"] = n + 1
        st.rerun()

    st.markdown("**Filter** – kryssa i de du vill använda")
    aktiva = {}
    f = st.columns(2)
    with f[0]:
        st.markdown("*Teknik och timing*")
        if st.checkbox("Över SMA 200 (trend)", True):
            aktiva["trend"] = True
        if st.checkbox("Stadium 2 (uppgång)", False):
            aktiva["stadium2"] = True
        c = st.columns([2, 1])
        if c[0].checkbox("Inte rusat: högst … över SMA 50", True):
            aktiva["ej_rusat"] = c[1].number_input("%", 1, 50, 15, key="sc_r", label_visibility="collapsed") / 100
        c = st.columns([2, 1])
        if c[0].checkbox("Nära stöd: högst … över stödet", False):
            aktiva["nara_stod"] = c[1].number_input("%", 1, 20, 3, key="sc_s", label_visibility="collapsed") / 100
        c = st.columns([2, 1])
        if c[0].checkbox("RSI under …", False):
            aktiva["rsi"] = c[1].number_input("RSI", 10, 90, 40, key="sc_rsi", label_visibility="collapsed")
        if st.checkbox("Positiv candle senaste 5 dagarna", False):
            aktiva["candle"] = True
    with f[1]:
        st.markdown("*Fundamenta och värdering*")
        c = st.columns([2, 1])
        if c[0].checkbox("Stigande omsättning: minst … per år", True):
            aktiva["omsattning"] = c[1].number_input("%", 0, 50, 3, key="sc_o", label_visibility="collapsed") / 100
        c = st.columns([2, 1])
        if c[0].checkbox("Stabil marginal: varierar högst …", True):
            aktiva["marginal"] = c[1].number_input("p.e.", 1, 20, 3, key="sc_m", label_visibility="collapsed",
                                                   help="Procentenheter i standardavvikelse mellan åren.") / 100
        if st.checkbox("Insiderköp senaste 12 mån", False, help="Data finns främst för amerikanska bolag. För svenska: "
                                                               "kolla Finansinspektionens insynsregister."):
            aktiva["insider"] = True
        if st.checkbox("Värdering: billig eller rimlig", True):
            aktiva["vardering"] = True

    if not valda:
        st.info("Välj minst en aktie.")
        return
    if st.button("Kör screening", type="primary"):
        st.session_state["sc_kor"] = tuple(valda)
    if st.session_state.get("sc_kor") != tuple(valda):
        st.info("Klicka på Kör screening. Första gången tar det en stund – data hämtas för varje bolag.")
        return

    rader = []
    prog = st.progress(0.0, text="Hämtar data …")
    for i, t in enumerate(valda):
        rader.append(_rad(t))
        prog.progress((i + 1) / len(valda), text=f"Hämtar {t} …")
    prog.empty()
    ok = [r for r in rader if r.get("ok")]
    saknas = [r["ticker"] for r in rader if not r.get("ok")]
    if saknas:
        st.warning("Ingen kursdata för: " + ", ".join(saknas))
    if not ok:
        return

    tabell = []
    for r in ok:
        k = S.klarar(r, aktiva)
        kanda = [v for v in k.values() if v is not None]
        antal = sum(1 for v in kanda if v)
        tabell.append({
            "Aktie": f"{sokruta.flagga(r['ticker'])} {r['ticker']}",
            "Klarar": f"{antal} av {len(aktiva)}",
            "_antal": antal, "_alla": antal == len(aktiva) and len(kanda) == len(aktiva),
            "Kurs": r["pris"],
            "Trend": I.STADIER.get(r["stadium"], "–").split(" – ")[-1],
            "Över SMA 200": _pct(r["avst200"], 0, True), "Över SMA 50": _pct(r["avst50"], 0, True),
            "RSI": None if r.get("rsi") is None else round(r["rsi"]), "Till stöd": _pct(r["till_stod"], 1),
            "Omsättning/år": _pct(r["oms_3"], 1, True), "Marginal": _pct(r["marginal"], 0),
            "Insiderköp": "–" if r.get("insiderkop") is None else str(r["insiderkop"]),
            "Värdering": V.ZONER[r["zon"]] if r.get("zon") is not None else "–",
            **{"✓ " + S.FILTER[nyckel][0]: ("✅" if v else "❌" if v is False else "–") for nyckel, v in k.items()},
        })
    df = pd.DataFrame(tabell).sort_values(["_alla", "_antal"], ascending=False)
    alla = df[df["_alla"]]

    farg = "#0F766E" if len(alla) else "#A16207"
    rubrik = (f"{len(alla)} av {len(ok)} bolag klarar alla {len(aktiva)} filter" if aktiva
              else f"{len(ok)} bolag – inga filter valda")
    st.markdown(f"<div style='border:1px solid {farg};border-radius:16px;padding:18px 22px;margin:10px 0;background:#FFFFFF'>"
                f"<div style='font-size:24px;font-weight:800;color:#0E1726'>{html.escape(rubrik)}</div>"
                f"<div style='font-size:15px;color:#303B4F;margin-top:4px'>"
                + (html.escape(", ".join(alla["Aktie"])) if len(alla) else "Inget bolag klarar alla filter – prova att slå av något, "
                   "eller vänta: det kan vara ett läge där det är klokt att inte köpa.")
                + f"</div><div style='font-size:13px;color:#5B6577;margin-top:6px'>Makroläge: {html.escape(regim)}</div></div>",
                unsafe_allow_html=True)

    visa_kol = ["Aktie", "Klarar"] + ["✓ " + S.FILTER[k][0] for k in aktiva] + \
        ["Kurs", "Trend", "Över SMA 200", "Över SMA 50", "RSI", "Till stöd", "Omsättning/år", "Marginal", "Insiderköp", "Värdering"]
    st.dataframe(df[visa_kol], hide_index=True, width="stretch",
                 column_config={"Kurs": st.column_config.NumberColumn(format="%.2f")})
    st.caption("✅ = klarar filtret, ❌ = klarar inte, – = data saknas. Sorterat efter flest uppfyllda filter. Välj en aktie i "
               "Aktieanalys för hela den tekniska och fundamentala analysen. Värderingen bygger på P/E mot de senaste 5 åren. "
               "Data från Yahoo – kontrollera innan du köper, och gå igenom checklistan innan köp.")
    with st.expander("Vad betyder filtren?"):
        for k, (namn, forkl) in S.FILTER.items():
            st.markdown(f"**{namn}** – {forkl}")
        st.caption("Forskning: trendfilter (Faber 2007), lönsamhet (Novy-Marx 2013), insiderköp (Lakonishok & Lee 2001), "
                   "aktier nära sina högsta nivåer (George & Hwang 2004). Candles har svagt stöd (Marshall, Young & Rose 2006). "
                   "Testa kombinationerna historiskt i Backtest → Kombinationstest.")
