"""Vyn Screening: faktorbetyg med kursdiagram, nyckeltalstabell, swingfilter och bevakningslistor."""
import html
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
import streamlit as st

import backtest as B
import betyg as BT
import data
import indikatorer as I
import nyckeltal as N
import screening as S
import sokruta
import tv

GRUPPER = {
    "OMXS30": list(B.OMXS30),
    "Dagligvaror Sverige": ["ESSITY-B.ST", "AXFO.ST", "AAK.ST", "CLA-B.ST", "SCST.ST", "MSON-B.ST", "DUNI.ST", "HUMBLE.ST"],
    "Stora USA-bolag": ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "BRK-B", "JPM", "V", "JNJ", "PG", "XOM", "KO", "PEP", "WMT"],
}
STANDARDKOLUMNER = ["pe", "ps", "rev", "rev_g", "eps", "eps_g", "ebitda_m", "ebit_m", "pretax_m", "roe", "ev_ebit", "nd_ebitda", "direkt"]


def _pct(x, dec=0, sign=False):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "–"
    s = f"{x * 100:.{dec}f} %".replace(".", ",").replace("-", "−")
    return "+" + s if sign and x > 0 else s


def _stj(x):
    return "–" if x is None else f"{BT.stjarnor(x)} {x:.1f}".replace(".", ",")


@st.cache_data(ttl=3600, show_spinner=False)
def _index(kod):
    h = data.kurs_historik(kod)
    return h["Close"] if not h.empty else pd.Series(dtype=float)


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def _rad(ticker):
    try:
        return S.rad(data.hamta(ticker), _index(BT.indexkod(ticker)))
    except Exception:
        return {"ticker": ticker, "ok": False}


# ---------- Bevakningslistor (sparas i adressen, som portföljen) ----------

def _las_listor():
    if "bev" not in st.session_state:
        txt = st.query_params.get("bl", "")
        listor = {}
        for del_ in txt.split("|"):
            if "~" in del_:
                namn, t = del_.split("~", 1)
                listor[namn] = [x for x in t.split(",") if x]
        st.session_state["bev"] = listor
    return st.session_state["bev"]


def _spara_listor(listor):
    st.session_state["bev"] = listor
    if listor:
        st.query_params["bl"] = "|".join(f"{n}~{','.join(t)}" for n, t in listor.items())
    else:
        st.query_params.pop("bl", None)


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
        st.caption("Makron anger du själv – det finns ingen pålitlig gratisdata för svensk tillväxt och inflation. "
                   "Använd läget för att bestämma hur mycket risk du tar, inte vilken aktie du väljer.")
    return namn


def _valj_aktier(listor):
    st.markdown("**Vilka aktier?**")
    if "sc_valda" not in st.session_state:
        st.session_state["sc_valda"] = list(GRUPPER["OMXS30"])
    knappar = st.columns(len(GRUPPER) + len(listor) or 1)
    alla_grupper = {**GRUPPER, **{f"⭐ {n}": t for n, t in listor.items()}}
    for kol, (namn, lista) in zip(knappar, alla_grupper.items()):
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
    return valda


def _filter():
    with st.expander("Filter: minsta betyg, sektor och börslista", expanded=False):
        st.caption("Sätt 0 för att inte filtrera på en faktor.")
        k = st.columns(6)
        minsta = {f: k[i].number_input(f, 0.0, 5.0, 0.0, 0.5, key=f"sc_min_{f}", help=BT.BESKRIVNING[f])
                  for i, f in enumerate(BT.FAKTORER)}
    with st.expander("Swingfilter (teknik och timing)", expanded=False):
        aktiva = {}
        f = st.columns(2)
        with f[0]:
            if st.checkbox("Över SMA 200 (trend)", False, key="sw_trend"):
                aktiva["trend"] = True
            if st.checkbox("Stadium 2 (uppgång)", False, key="sw_st2"):
                aktiva["stadium2"] = True
            c = st.columns([2, 1])
            if c[0].checkbox("Inte rusat: högst … över SMA 50", False, key="sw_rus"):
                aktiva["ej_rusat"] = c[1].number_input("%", 1, 50, 15, key="sc_r", label_visibility="collapsed") / 100
        with f[1]:
            c = st.columns([2, 1])
            if c[0].checkbox("Nära stöd: högst … över stödet", False, key="sw_stod"):
                aktiva["nara_stod"] = c[1].number_input("%", 1, 20, 3, key="sc_s", label_visibility="collapsed") / 100
            c = st.columns([2, 1])
            if c[0].checkbox("RSI under …", False, key="sw_rsi"):
                aktiva["rsi"] = c[1].number_input("RSI", 10, 90, 40, key="sc_rsi", label_visibility="collapsed")
            if st.checkbox("Positiv candle senaste 5 dagarna", False, key="sw_candle"):
                aktiva["candle"] = True
            if st.checkbox("Insiderköp senaste 12 mån", False, key="sw_ins",
                           help="Data finns främst för amerikanska bolag. Svenska: FI:s insynsregister."):
                aktiva["insider"] = True
    return minsta, aktiva


def _hamta_alla(valda):
    rader = [None] * len(valda)
    prog = st.progress(0.0, text="Hämtar data …")
    try:
        from streamlit.runtime.scriptrunner import add_script_run_ctx, get_script_run_ctx
        ctx = get_script_run_ctx()
    except Exception:
        ctx = add_script_run_ctx = None

    def jobb(i_t):
        i, t = i_t
        return i, _rad(t)
    with ThreadPoolExecutor(max_workers=4, initializer=(lambda: add_script_run_ctx(None, ctx)) if ctx else None) as ex:
        klara = 0
        for i, r in ex.map(jobb, enumerate(valda)):
            rader[i] = r
            klara += 1
            prog.progress(klara / len(valda), text=f"Hämtar {valda[i]} … ({klara} av {len(valda)})")
    prog.empty()
    return rader


def visa():
    st.title("Screening")
    st.caption("Faktorbetyg, nyckeltal och swingfilter för en hel lista aktier. Klicka på en rad för att se kursdiagrammet.")
    regim = _makro()
    listor = _las_listor()
    valda = _valj_aktier(listor)
    minsta, aktiva = _filter()
    if not valda:
        st.info("Välj minst en aktie.")
        return
    if st.button("Kör screening", type="primary"):
        st.session_state["sc_kor"] = tuple(valda)
    if st.session_state.get("sc_kor") != tuple(valda):
        st.info("Klicka på Kör screening. Första gången tar det 1–2 minuter för 30 bolag – sedan sparas datan i 6 timmar.")
        return

    rader = _hamta_alla(valda)
    ok = [r for r in rader if r and r.get("ok")]
    saknas = [r["ticker"] for r in rader if r and not r.get("ok")]
    if saknas:
        st.warning("Ingen data för: " + ", ".join(saknas))
    if not ok:
        return

    sektorer = sorted({r["sektor"] for r in ok})
    k = st.columns(2)
    val_sekt = k[0].multiselect("Sektor", sektorer, default=sektorer, key="sc_sektor")
    val_lista = k[1].multiselect("Börslista", ["Large Cap", "Mid Cap", "Small Cap", "–"],
                                 default=["Large Cap", "Mid Cap", "Small Cap", "–"], key="sc_lista",
                                 help="Uppskattad från börsvärdet: Large Cap ≥ 1 mdr EUR, Mid Cap ≥ 150 mn EUR.")
    ok = [r for r in ok if r["sektor"] in val_sekt and r["borslista"] in val_lista]
    for r in ok:
        sw = S.klarar(r, aktiva)
        r["_sw"] = sw
        r["_alla"] = S.klarar_betyg(r, minsta) and all(v for v in sw.values())
    alla = [r for r in ok if r["_alla"]]
    n_filter = sum(1 for v in minsta.values() if v) + len(aktiva)
    farg = "#0F766E" if alla else "#A16207"
    rubrik = (f"{len(alla)} av {len(ok)} bolag klarar alla {n_filter} filter" if n_filter else f"{len(ok)} bolag – inga filter valda")
    namnlista = ", ".join(r["ticker"] for r in alla) if (n_filter and alla) else (
        "Inget bolag klarar alla filter – prova att sänka något, eller vänta: det kan vara ett läge där det är klokt att inte köpa."
        if n_filter else "Sätt minsta betyg eller swingfilter ovan för att sålla.")
    st.markdown(f"<div style='border:1px solid {farg};border-radius:16px;padding:16px 22px;margin:10px 0;background:#FFFFFF'>"
                f"<div style='font-size:22px;font-weight:800;color:#0E1726'>{html.escape(rubrik)}</div>"
                f"<div style='font-size:15px;color:#303B4F;margin-top:4px'>{html.escape(namnlista)}</div>"
                f"<div style='font-size:13px;color:#5B6577;margin-top:6px'>Makroläge: {html.escape(regim)}</div></div>",
                unsafe_allow_html=True)
    visa_rader = alla if (n_filter and st.toggle("Visa bara bolag som klarar alla filter", value=bool(alla), key="sc_bara")) else ok
    if not visa_rader:
        return

    f1, f2, f3 = st.tabs(["Faktorbetyg", "Nyckeltal", "Swingfilter"])
    with f1:
        _flik_betyg(visa_rader, listor)
    with f2:
        _flik_nyckeltal(visa_rader)
    with f3:
        _flik_swing(visa_rader, aktiva)


def _flik_betyg(rader, listor):
    sortera = st.selectbox("Sortera efter", ["Fundamenta", "Trend", "Vinst", "Kvalitet", "Värdering", "Risk"], key="sc_sort")
    rader = sorted(rader, key=lambda r: -(r["betyg"].get(sortera) or 0))
    df = pd.DataFrame([{"Namn": f"{sokruta.flagga(r['ticker'])} {r['namn']} ({r['ticker']})",
                        "Trendbetyg": _stj(r["betyg"]["Trend"]), "Vinst": _stj(r["betyg"]["Vinst"]),
                        "Kvalitet": _stj(r["betyg"]["Kvalitet"]), "Värdering": _stj(r["betyg"]["Värdering"]),
                        "Risk": _stj(r["betyg"]["Risk"]), "Fundamenta": _stj(r["betyg"]["Fundamenta"]),
                        "Sektor": r["sektor"]} for r in rader])
    v, h = st.columns([1.35, 1])
    with v:
        konf = {f: st.column_config.TextColumn(f, help=BT.BESKRIVNING.get(f if f != "Trendbetyg" else "Trend"))
                for f in ["Trendbetyg", "Vinst", "Kvalitet", "Värdering", "Risk", "Fundamenta"]}
        try:
            ev = st.dataframe(df, hide_index=True, width="stretch", height=min(38 * len(df) + 40, 720), column_config=konf,
                              on_select="rerun", selection_mode="single-row", key="sc_tabell")
            valda = list(ev.selection.rows) if hasattr(ev, "selection") and isinstance(ev.selection.rows, list) else []
        except TypeError:
            st.dataframe(df, hide_index=True, width="stretch", column_config=konf)
            valda = []
        st.caption("★ = betyg 1–5 avrundat, siffran visar decimalen. Risk: högre = lägre risk. "
                   "Klicka på en rad för diagrammet. Öppna aktien i Aktieanalys för hela genomgången.")
    vald = rader[valda[0]] if valda else rader[0]
    with h:
        st.markdown(f"**{html.escape(vald['namn'])}** ({vald['ticker']})")
        tv.diagram(vald["ticker"], hojd=520)
        c = st.columns(2)
        c[0].link_button("Öppna i Aktieanalys", f"?ticker={vald['ticker']}")
        with c[1].popover("⭐ Lägg i bevakningslista"):
            namn = st.selectbox("Lista", list(listor) + ["Ny lista …"], key="bev_val")
            if namn == "Ny lista …":
                namn = st.text_input("Namn på ny lista", key="bev_ny").strip().replace("|", "").replace("~", "")
            if st.button("Lägg till", key="bev_lagg", disabled=not namn):
                ny = dict(listor)
                ny.setdefault(namn, [])
                if vald["ticker"] not in ny[namn]:
                    ny[namn].append(vald["ticker"])
                _spara_listor(ny)
                st.success(f"{vald['ticker']} lagd i {namn}. Bokmärk sidan så sparas listan.")
    if listor:
        with st.expander("Hantera bevakningslistor"):
            for namn, t in listor.items():
                c = st.columns([3, 1])
                c[0].markdown(f"**{html.escape(namn)}**: {', '.join(t) or '–'}")
                if c[1].button("Ta bort lista", key=f"bev_del_{namn}"):
                    ny = {k: v for k, v in listor.items() if k != namn}
                    _spara_listor(ny)
                    st.rerun()
            st.caption("Listorna sparas i adressen – bokmärk sidan efter en ändring. Välj en lista under Vilka aktier? (⭐).")


def _flik_nyckeltal(rader):
    alt_ = list(N.MATT)
    valda = st.multiselect("Kolumner", alt_, default=STANDARDKOLUMNER, format_func=lambda k: N.MATT[k][0], key="sc_kol")
    rad = []
    for r in rader:
        x = {"Namn": f"{sokruta.flagga(r['ticker'])} {r['namn']} ({r['ticker']})"}
        for k in valda:
            v = r["nyckeltal"].get(k)
            typ = N.MATT[k][2]
            x[N.MATT[k][0]] = None if v is None else (v * 100 if typ == "pct" else v / 1e6 if typ == "belopp" else v)
        rad.append(x)
    konf = {}
    for k in valda:
        namn, _, typ, _, forkl = N.MATT[k]
        fmt = "%.1f %%" if typ == "pct" else "%.0f mn" if typ == "belopp" else "%.2f"
        konf[namn] = st.column_config.NumberColumn(namn, format=fmt, help=forkl)
    st.dataframe(pd.DataFrame(rad), hide_index=True, width="stretch", column_config=konf)
    st.caption("Senaste värden: rullande 12 månader (eller senaste år), värderingstal på dagens kurs. Belopp i miljoner i bolagets "
               "rapportvaluta. Klicka på en kolumnrubrik för att sortera. Samma siffror som i Aktieanalys.")


def _flik_swing(rader, aktiva):
    tabell = []
    for r in rader:
        sw = r["_sw"]
        kanda = [v for v in sw.values() if v is not None]
        rad = {"Namn": f"{sokruta.flagga(r['ticker'])} {r['ticker']}",
               "Klarar": f"{sum(1 for v in kanda if v)} av {len(aktiva)}" if aktiva else "–",
               "Kurs": r["pris"], "Trend": I.STADIER.get(r["stadium"], "–").split(" – ")[-1],
               "Mot SMA 200": _pct(r["avst200"], 0, True), "Mot SMA 50": _pct(r["avst50"], 0, True),
               "RSI": None if r.get("rsi") is None else round(r["rsi"]), "Till stöd": _pct(r["till_stod"], 1),
               "Insiderköp": "–" if r.get("insiderkop") is None else str(r["insiderkop"])}
        rad.update({"✓ " + S.SWINGFILTER[k][0]: ("✅" if v else "❌" if v is False else "–") for k, v in sw.items()})
        tabell.append(rad)
    st.dataframe(pd.DataFrame(tabell), hide_index=True, width="stretch",
                 column_config={"Kurs": st.column_config.NumberColumn(format="%.2f")})
    st.caption("✅ = klarar filtret, ❌ = klarar inte, – = data saknas. Slå på filtren under Swingfilter ovan.")
    with st.expander("Vad betyder filtren?"):
        for namn, forkl in S.SWINGFILTER.values():
            st.markdown(f"**{namn}** – {forkl}")
        st.caption("Forskning: trendfilter (Faber 2007), insiderköp (Lakonishok & Lee 2001). Candles har svagt stöd "
                   "(Marshall, Young & Rose 2006). Testa kombinationerna i Backtest → Kombinationstest.")
