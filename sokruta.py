"""Sökruta med förslag medan man skriver: flagga, bolagsnamn, ticker och börs.

Använder komponenten streamlit-searchbox. Finns den inte faller rutan tillbaka
på ett textfält + en lista med träffar.
"""
import streamlit as st

import data

try:
    from streamlit_searchbox import st_searchbox
except Exception:  # komponenten saknas
    st_searchbox = None

# Ticker-ändelse hos Yahoo → land (ISO-kod)
ANDELSE = {
    "ST": "SE", "HE": "FI", "CO": "DK", "OL": "NO", "IC": "IS", "L": "GB", "IL": "GB", "DE": "DE", "F": "DE",
    "BE": "DE", "MU": "DE", "SG": "DE", "HM": "DE", "PA": "FR", "AS": "NL", "BR": "BE", "LS": "PT", "MI": "IT",
    "MC": "ES", "SW": "CH", "VI": "AT", "IR": "IE", "WA": "PL", "PR": "CZ", "AT": "GR", "IS": "TR", "TO": "CA",
    "V": "CA", "NE": "CA", "CN": "CA", "MX": "MX", "SA": "BR", "BA": "AR", "SN": "CL", "AX": "AU", "NZ": "NZ",
    "HK": "HK", "T": "JP", "KS": "KR", "KQ": "KR", "TW": "TW", "TWO": "TW", "SS": "CN", "SZ": "CN", "NS": "IN",
    "BO": "IN", "SI": "SG", "JK": "ID", "BK": "TH", "KL": "MY", "TA": "IL", "JO": "ZA", "SR": "SA", "QA": "QA",
}


def landkod(ticker: str) -> str | None:
    if not ticker:
        return None
    if "." not in ticker:
        return None if ticker.endswith("=X") or ticker.startswith("^") else "US"
    return ANDELSE.get(ticker.rsplit(".", 1)[1].upper())


def flagga(ticker: str) -> str:
    kod = landkod(ticker)
    if not kod:
        return "🏳️"
    return "".join(chr(0x1F1E6 + ord(c) - ord("A")) for c in kod)


@st.cache_data(ttl=3600, show_spinner=False)
def _sok(term: str):
    return data.sok(term, antal=10)


def _etikett(t, namn, bors):
    return f"{flagga(t)}  {namn}  ·  {t}  ·  {bors}"


def _forslag(term: str):
    if not term or len(term.strip()) < 2:
        return []
    return [(_etikett(t, n, b), t) for t, n, b in _sok(term.strip()) if t]


def valj_aktie(key: str, label: str, placeholder: str = "Börja skriva, t.ex. Volvo, Nvidia eller AAPL …"):
    """Visar sökrutan och returnerar vald ticker (eller None)."""
    if st_searchbox is not None:
        return st_searchbox(_forslag, placeholder=placeholder, label=label, key=key)
    fras = st.text_input(label, placeholder=placeholder, key=f"{key}_text")
    traffar = _sok(fras.strip()) if fras and len(fras.strip()) >= 2 else []
    if not traffar:
        if fras:
            st.caption("Inga träffar.")
        return None
    val = st.radio("Välj bolag", traffar, format_func=lambda x: _etikett(*x), key=f"{key}_val",
                   label_visibility="collapsed")
    return val[0] if val else None
