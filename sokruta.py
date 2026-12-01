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


VALUTA = {"SE": "SEK", "FI": "EUR", "DK": "DKK", "NO": "NOK", "IS": "ISK", "GB": "GBP", "DE": "EUR", "FR": "EUR",
          "NL": "EUR", "BE": "EUR", "PT": "EUR", "IT": "EUR", "ES": "EUR", "CH": "CHF", "AT": "EUR", "IE": "EUR",
          "PL": "PLN", "CA": "CAD", "US": "USD", "AU": "AUD", "HK": "HKD", "JP": "JPY", "CN": "CNY", "IN": "INR"}
# Andrahandsnoteringar: amerikanska OTC-listor (ofta ADR) och tyska regionala börser
OTC = {"PNK", "OQB", "OQX", "OBB", "OTC", "PINK", "OEM", "OGM"}
TYSK_REGIONAL = {"F", "BE", "DU", "HM", "MU", "SG", "HA", "TI"}


def andrahand(ticker: str, exchange: str = "") -> str | None:
    """Returnerar en förklaring om noteringen inte är bolagets huvudnotering."""
    if (exchange or "").upper() in OTC:
        return "OTC/ADR i USA – inte huvudnoteringen"
    if "." in (ticker or "") and ticker.rsplit(".", 1)[1].upper() in TYSK_REGIONAL:
        return "tysk andrahandsnotering"
    return None


def valuta(ticker: str) -> str:
    return VALUTA.get(landkod(ticker) or "", "")


def flagga(ticker: str) -> str:
    if ticker.endswith("=F"):
        return "🛢️"
    if ticker.startswith("^"):
        return "📈"
    if ticker.endswith("-USD") or ticker.endswith("-EUR"):
        return "🪙"
    kod = landkod(ticker)
    if not kod:
        return "🏳️"
    return "".join(chr(0x1F1E6 + ord(c) - ord("A")) for c in kod)


ALLA_TYPER = ("EQUITY", "ETF", "FUTURE", "INDEX", "CRYPTOCURRENCY", "MUTUALFUND")


@st.cache_data(ttl=3600, show_spinner=False)
def _sok(term: str, alla: bool = False):
    try:
        return data.sok(term, antal=10, typer=ALLA_TYPER) if alla else data.sok(term, antal=10)
    except TypeError:  # äldre data.py utan typer
        return data.sok(term, antal=10)


def _etikett(t, namn, bors, exchange=""):
    delar = [f"{flagga(t)}  {namn}", t, bors]
    if valuta(t):
        delar.append(valuta(t))
    extra = andrahand(t, exchange)
    if extra:
        delar.append(f"⚠ {extra}")
    return "  ·  ".join(delar)


def _sorterad(traffar):
    """Huvudnoteringar först, andrahandsnoteringar (OTC, tyska regionala) sist."""
    return sorted(traffar, key=lambda x: 1 if andrahand(x[0], x[3] if len(x) > 3 else "") else 0)


def _forslag(term: str):
    if not term or len(term.strip()) < 2:
        return []
    return [(_etikett(*x), x[0]) for x in _sorterad(_sok(term.strip())) if x[0]]


def _forslag_alla(term: str):
    if not term or len(term.strip()) < 2:
        return []
    return [(_etikett(*x), x[0]) for x in _sorterad(_sok(term.strip(), True)) if x[0]]


def valj_aktie(key: str, label: str, placeholder: str = "Börja skriva, t.ex. Volvo, Nvidia eller AAPL …",
               alla_typer: bool = False):
    """Visar sökrutan och returnerar vald ticker (eller None). alla_typer=True tar även med råvaror, index och krypto."""
    if st_searchbox is not None:
        return st_searchbox(_forslag_alla if alla_typer else _forslag, placeholder=placeholder, label=label, key=key)
    fras = st.text_input(label, placeholder=placeholder, key=f"{key}_text")
    traffar = _sorterad(_sok(fras.strip(), alla_typer)) if fras and len(fras.strip()) >= 2 else []
    if not traffar:
        if fras:
            st.caption("Inga träffar.")
        return None
    val = st.radio("Välj", traffar, format_func=lambda x: _etikett(*x), key=f"{key}_val",
                   label_visibility="collapsed")
    return val[0] if val else None
