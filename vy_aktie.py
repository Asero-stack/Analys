"""Aktieanalys för en vald aktie: rubrik, flikarna och teknisk analys."""
import pandas as pd
import streamlit as st

import betyg
import data
import fundamenta as F
import vy_bolag
import vy_strategier
import vy_teknisk

FLIK_FRAN_URL = {"oversikt": 0, "lonsamhet": 1, "vardering": 6, "fairvalue": 6, "tillvaxt": 3, "finansiell": 4,
                 "utdelning": 5, "teknisk": 7, "strategier": 8}


def _sv(x, dec=1):
    return f"{x:,.{dec}f}".replace(",", " ").replace(".", ",")


def num(x, dec=1):
    return "saknas" if x is None else _sv(x, dec).replace("-", "−")


@st.cache_data(ttl=900, show_spinner=False)
def ladda(ticker):
    return data.hamta(ticker)


@st.cache_data(ttl=3600, show_spinner=False)
def index_kurs(kod):
    h = data.kurs_historik(kod)
    return h["Close"] if not h.empty else pd.Series(dtype=float)


def visa(ticker, wacc, tg, scen):
    with st.spinner(f"Hämtar färsk data för {ticker} …"):
        d = ladda(ticker)
    r = F.analysera(d, wacc, tg, scen)
    g = r["g"]
    V = g["rapportvaluta"] or g["valuta"] or ""

    if not g["rev"] and not g["pris"]:
        st.error(f"Hittade ingen data för {ticker}. Kontrollera tickern (svenska aktier slutar på .ST).")
        return

    # ---------- Rubrik och färskhet ----------

    st.title(g["namn"])
    info = d["info"]
    rapport = pd.Timestamp(g["senaste_rapport"]).date() if g["senaste_rapport"] is not None else "okänt"
    st.caption(f"{d['ticker']} · {info.get('exchange', '')} · Kurs {num(g['pris'], 2)} {g['valuta'] or ''} · "
               f"Data hämtad {d['hamtad']:%Y-%m-%d %H:%M} (kursen kan vara fördröjd ca 15 min) · "
               f"Senaste rapport: {rapport} · Flöden avser {g['rev_period']}")
    if g["valutavarning"]:
        st.warning(f"Kursen är i {g['valuta']} men rapporterna i {g['rapportvaluta']}. "
                   "Värderingstalen kan bli fel – kontrollera dem mot en annan källa.")
    dagar = (pd.Timestamp.now() - pd.Timestamp(g["senaste_rapport"])).days if g["senaste_rapport"] is not None else None
    if dagar is not None and dagar > 120:
        st.warning(f"Senaste rapporten är {dagar} dagar gammal. En ny rapport kan ha släppts som Yahoo ännu inte lagt in.")

    VYER = vy_bolag.FLIKAR + ["Teknisk analys", "Strategier"]
    _vy_start = FLIK_FRAN_URL.get(st.query_params.get("vy", ""), 0)
    vy = st.radio("Vy", VYER, index=_vy_start, horizontal=True, label_visibility="collapsed", key="aktie_vy")
    if vy == "Strategier":
        vy_strategier.aktie(d, index_kurs(betyg.indexkod(d["ticker"])))
        st.caption("Utbildning och analysverktyg, inte finansiell rådgivning.")
        return
    if vy == "Teknisk analys":
        vy_teknisk.visa(d, g, r)
        st.caption("Data från Yahoo Finance via yfinance – gratis, för eget bruk, utan garanti för korrekthet. "
                   "Utbildning och analysverktyg, inte finansiell rådgivning.")
        return

    frek_namn, ar = "Kvartal", 3
    if vy not in ("Översikt", "Fair value"):
        c1, c2, _ = st.columns([2, 1, 2])
        frek_namn = c1.radio("Period", list(vy_bolag.FREKVENS), horizontal=True, key="aktie_frek", label_visibility="collapsed")
        ar = c2.selectbox("Historik", [3, 5, 10], format_func=lambda x: f"{x} år", key="aktie_ar", label_visibility="collapsed")


    vy_bolag.visa(d, g, r, vy, frek_namn, ar, wacc, tg, index_kurs(betyg.indexkod(d["ticker"])))
    st.caption("Data från Yahoo Finance via yfinance" + (" och SEC EDGAR" if d.get("sec") else "") +
               " – gratis, för eget bruk, utan garanti för korrekthet. Utbildning och analysverktyg, inte finansiell rådgivning.")
