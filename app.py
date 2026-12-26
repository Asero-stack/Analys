"""ProInvesting – eget analysverktyg.

Starta med:  streamlit run app.py
"""
import datetime as dt

import pandas as pd
import streamlit as st

import data
import vy_aktie
import vy_listor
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


# ---------- Lägen ----------

@st.cache_data(ttl=3600, show_spinner=False)
def sok(fras):
    return data.sok(fras)


FOT = ("Data från Yahoo Finance via yfinance – gratis, för eget bruk, utan garanti för korrekthet. "
       "Utbildning och analysverktyg, inte finansiell rådgivning.")
LAGEN = ["Screening", "Portfölj", "Backtest", "Drivkrafter"]
_qvy = st.query_params.get("vy", "")
_start = {"portfolj": 1, "backtest": 2, "drivkrafter": 3}.get(_qvy, 0)
with st.sidebar:
    lage = st.radio("Vad vill du göra?", LAGEN, index=_start)
if lage == "Drivkrafter":
    vy_drivkrafter.visa()
    st.caption(FOT.replace("Yahoo Finance via yfinance", "Yahoo Finance och FRED"))
    st.stop()
if lage == "Backtest":
    vy_backtest.visa()
    st.caption(FOT)
    st.stop()
if lage == "Portfölj":
    vy_portfolj.visa()
    st.caption(FOT)
    st.stop()

# ---------- Screening: sök en aktie eller screena en marknad ----------

MARKNAD, AKTIE, LISTOR = "🌍 Screena marknad", "📄 Aktieanalys", "📋 Listor"
if "sc_lage" not in st.session_state:
    fran_url = st.query_params.get("ticker", "").strip()
    st.session_state["sc_lage"] = AKTIE if (fran_url or _qvy in vy_aktie.FLIK_FRAN_URL) else (LISTOR if _qvy == "listor" else MARKNAD)
    if fran_url:
        traffar = sokruta._sorterad(sok(fran_url))
        exakt = [t for t in traffar if t[0] and t[0].upper() == fran_url.upper()]
        st.session_state["vald_ticker"] = (exakt or traffar or [(fran_url.upper(),)])[0][0]

k1, k2 = st.columns([3, 2])
with k1:
    vald = sokruta.valj_aktie("sok_aktie", "🔎 Sök en enskild aktie för analys", "Skriv bolagsnamn eller ticker …")
    if vald and vald != st.session_state.get("sok_senast"):
        st.session_state["sok_senast"] = vald
        st.session_state["vald_ticker"] = vald
        st.session_state["sc_lage"] = AKTIE
with k2:
    try:
        st.segmented_control("Läge", [MARKNAD, LISTOR, AKTIE], key="sc_lage", label_visibility="hidden")
    except Exception:
        st.radio("Läge", [MARKNAD, LISTOR, AKTIE], key="sc_lage", horizontal=True, label_visibility="hidden")
if not st.session_state.get("sc_lage"):
    st.session_state["sc_lage"] = MARKNAD

if st.session_state["sc_lage"] == MARKNAD:
    vy_screening.visa()
    st.caption(FOT)
    st.stop()
if st.session_state["sc_lage"] == LISTOR:
    vy_listor.visa()
    st.caption(FOT)
    st.stop()

ticker = st.session_state.get("vald_ticker") or "AAPL"
with st.sidebar:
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
def _tillbaka():
    st.session_state["sc_lage"] = MARKNAD
    st.session_state["fran_screening"] = False


if st.session_state.get("fran_screening"):
    st.button("← Tillbaka till screeningen", on_click=_tillbaka)
vy_aktie.visa(ticker, wacc, tg, scen)
