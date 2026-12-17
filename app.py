"""ProInvesting – eget analysverktyg.

Starta med:  streamlit run app.py
"""
import datetime as dt

import pandas as pd
import streamlit as st

import data
import fundamenta as F
import vy_bolag
import betyg
import vy_teknisk
import vy_screening
import vy_portfolj
import vy_backtest
import vy_drivkrafter
import sokruta

st.set_page_config(page_title="ProInvesting – analys", layout="wide")

# ---------- Formatering ----------

def _sv(x, dec=1):
    return f"{x:,.{dec}f}".replace(",", " ").replace(".", ",")


def pct(x, dec=1, sign=False):
    if x is None:
        return "saknas"
    s = _sv(x * 100, dec) + " %"
    return ("+" + s) if sign and x > 0 else s.replace("-", "−")


def num(x, dec=1):
    return "saknas" if x is None else _sv(x, dec).replace("-", "−")


def big(x, valuta=""):
    if x is None:
        return "saknas"
    a = abs(x)
    s = (_sv(x / 1e9, 1) + " mdr") if a >= 1e9 else (_sv(x / 1e6, 1) + " mn") if a >= 1e6 else _sv(x, 0)
    return s.replace("-", "−") + (f" {valuta}" if valuta else "")


# ---------- Sidopanel ----------

@st.cache_data(ttl=900, show_spinner=False)
def ladda(ticker):
    return data.hamta(ticker)


@st.cache_data(ttl=3600, show_spinner=False)
def sok(fras):
    return data.sok(fras)


LAGEN = ["Aktieanalys", "Screening", "Portfölj", "Backtest", "Drivkrafter"]
_start = {"screening": 1, "portfolj": 2, "backtest": 3, "drivkrafter": 4}.get(st.query_params.get("vy", ""), 0)
with st.sidebar:
    lage = st.radio("Vad vill du göra?", LAGEN, index=_start)
if lage == "Screening":
    vy_screening.visa()
    st.caption("Data från Yahoo Finance via yfinance – gratis, för eget bruk, utan garanti för korrekthet. "
               "Utbildning och analysverktyg, inte finansiell rådgivning.")
    st.stop()
if lage == "Drivkrafter":
    vy_drivkrafter.visa()
    st.caption("Data från Yahoo Finance och FRED – gratis, för eget bruk, utan garanti för korrekthet. "
               "Utbildning och analysverktyg, inte finansiell rådgivning.")
    st.stop()
if lage == "Backtest":
    vy_backtest.visa()
    st.caption("Data från Yahoo Finance via yfinance – gratis, för eget bruk, utan garanti för korrekthet.")
    st.stop()
if lage == "Portfölj":
    vy_portfolj.visa()
    st.caption("Data från Yahoo Finance via yfinance – gratis, för eget bruk, utan garanti för korrekthet. "
               "Utbildning och analysverktyg, inte finansiell rådgivning.")
    st.stop()
if st.query_params.get("vy") in ("portfolj", "backtest", "screening", "drivkrafter"):
    st.query_params.pop("vy", None)

with st.sidebar:
    st.header("Välj aktie")
    vald = sokruta.valj_aktie("sok_aktie", "Sök bolag eller ticker")
    if vald:
        st.session_state["vald_ticker"] = vald
    if not st.session_state.get("vald_ticker"):
        fran_hemsidan = st.query_params.get("ticker", "").strip()
        if fran_hemsidan:
            traffar = sokruta._sorterad(sok(fran_hemsidan))
            exakt = [t for t in traffar if t[0] and t[0].upper() == fran_hemsidan.upper()]
            st.session_state["vald_ticker"] = (exakt or traffar or [(fran_hemsidan.upper(),)])[0][0]
    ticker = st.session_state.get("vald_ticker") or "AAPL"
    st.caption(f"Visar: {sokruta.flagga(ticker)} **{ticker}**")
    if st.button("Hämta färsk data nu", width="stretch"):
        st.cache_data.clear()

    st.header("Värdering")
    wacc = st.slider("Avkastningskrav (WACC)", 0.05, 0.14, 0.085, 0.005, format="%.3f")
    tg = st.slider("Evig tillväxt efter 10 år", 0.0, 0.04, 0.03, 0.005, format="%.3f")
    scen_txt = st.text_input("FCF-tillväxt per år i scenarierna (%)", "4, 7, 10")
    try:
        scen = tuple(float(x) / 100 for x in scen_txt.replace(";", ",").split(",") if x.strip())
    except ValueError:
        scen = (0.04, 0.07, 0.10)

if not ticker:
    st.info("Sök efter en aktie i panelen till vänster.")
    st.stop()

with st.spinner(f"Hämtar färsk data för {ticker} …"):
    d = ladda(ticker)
r = F.analysera(d, wacc, tg, scen)
g = r["g"]
V = g["rapportvaluta"] or g["valuta"] or ""

if not g["rev"] and not g["pris"]:
    st.error(f"Hittade ingen data för {ticker}. Kontrollera tickern (svenska aktier slutar på .ST).")
    st.stop()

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

VYER = vy_bolag.FLIKAR + ["Teknisk analys"]
_vy_start = {"oversikt": 0, "lonsamhet": 1, "vardering": 6, "fairvalue": 6, "tillvaxt": 3, "finansiell": 4,
             "utdelning": 5, "teknisk": 7}.get(st.query_params.get("vy", ""), 0)
vy = st.radio("Vy", VYER, index=_vy_start, horizontal=True, label_visibility="collapsed", key="aktie_vy")
if vy == "Teknisk analys":
    vy_teknisk.visa(d, g, r)
    st.caption("Data från Yahoo Finance via yfinance – gratis, för eget bruk, utan garanti för korrekthet. "
               "Utbildning och analysverktyg, inte finansiell rådgivning.")
    st.stop()

frek_namn, ar = "Kvartal", 3
if vy not in ("Översikt", "Fair value"):
    c1, c2, _ = st.columns([2, 1, 2])
    frek_namn = c1.radio("Period", list(vy_bolag.FREKVENS), horizontal=True, key="aktie_frek", label_visibility="collapsed")
    ar = c2.selectbox("Historik", [3, 5, 10], format_func=lambda x: f"{x} år", key="aktie_ar", label_visibility="collapsed")


@st.cache_data(ttl=3600, show_spinner=False)
def index_kurs(kod):
    h = data.kurs_historik(kod)
    return h["Close"] if not h.empty else pd.Series(dtype=float)


vy_bolag.visa(d, g, r, vy, frek_namn, ar, wacc, tg, index_kurs(betyg.indexkod(d["ticker"])))
st.caption("Data från Yahoo Finance via yfinance" + (" och SEC EDGAR" if d.get("sec") else "") +
           " – gratis, för eget bruk, utan garanti för korrekthet. Utbildning och analysverktyg, inte finansiell rådgivning.")
