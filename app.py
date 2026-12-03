"""Fundamental analys – eget verktyg.

Starta med:  streamlit run app.py
"""
import datetime as dt

import pandas as pd
import streamlit as st

import data
import fundamenta as F
import vy_bedomning
import vy_teknisk
import vy_screening
import vy_portfolj
import vy_backtest
import sokruta

st.set_page_config(page_title="Fundamental analys", layout="wide")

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


FARG = {"Mycket bra": "#0F766E", "Bra": "#0F766E", "OK": "#A16207", "Rimlig": "#A16207",
        "Svag": "#C2410C", "Dyr": "#C2410C", "Billig": "#0F766E", "Saknas": "#5B6577", "Info": "#4A5568"}


def chip(text):
    c = FARG.get(text, "#4A5568")
    return (f"<span style='padding:3px 10px;border-radius:999px;border:1px solid {c};color:{c};"
            f"font-size:13px;font-weight:600'>{text}</span>")


def avsnitt(nr, titel, betyg, rader, notis=None, forskning=None):
    with st.container(border=True):
        c1, c2 = st.columns([4, 1])
        c1.markdown(f"#### {nr}. {titel}")
        if betyg:
            c2.markdown(f"<div style='text-align:right;padding-top:10px'>{chip(betyg)}</div>", unsafe_allow_html=True)
        st.dataframe(pd.DataFrame(rader, columns=["Nyckeltal", "Värde"]), hide_index=True, width="stretch")
        if notis:
            st.caption(notis)
        if forskning:
            st.caption(f"Forskning: {forskning}")


# ---------- Sidopanel ----------

@st.cache_data(ttl=900, show_spinner=False)
def ladda(ticker):
    return data.hamta(ticker)


@st.cache_data(ttl=3600, show_spinner=False)
def sok(fras):
    return data.sok(fras)


LAGEN = ["Aktieanalys", "Screening / filter", "Portfölj", "Backtest"]
_start = {"screening": 1, "portfolj": 2, "backtest": 3}.get(st.query_params.get("vy", ""), 0)
with st.sidebar:
    lage = st.radio("Vad vill du göra?", LAGEN, index=_start)
if lage == "Screening / filter":
    vy_screening.visa()
    st.caption("Data från Yahoo Finance via yfinance – gratis, för eget bruk, utan garanti för korrekthet. "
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
if st.query_params.get("vy") in ("portfolj", "backtest", "screening"):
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
    peers_txt = st.text_input("Jämförelsebolag (tickers, kommaseparerade)", "",
                              help="T.ex. MSFT, GOOGL för Apple eller ATCO-A.ST, SAND.ST för Volvo")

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

VYER = ["Fundamental analys", "Teknisk analys", "Billig eller dyr?"]
start_vy = {"teknisk": 1, "vardering": 2}.get(st.query_params.get("vy", ""), 0)
vy = st.radio("Vy", VYER, index=start_vy, horizontal=True, label_visibility="collapsed")
if vy == "Teknisk analys":
    vy_teknisk.visa(d, g, r)
    st.caption("Data från Yahoo Finance via yfinance – gratis, för eget bruk, utan garanti för korrekthet. "
               "Utbildning och analysverktyg, inte finansiell rådgivning.")
    st.stop()
if vy == "Billig eller dyr?":
    vy_bedomning.visa(d, g, r)
    st.caption("Data från Yahoo Finance via yfinance – gratis, för eget bruk, utan garanti för korrekthet. "
               "Utbildning och analysverktyg, inte finansiell rådgivning.")
    st.stop()

b = r["betyg"]
fas_nu = r["fas"][0]["fas"] if r["fas"] else "saknas"
c1, c2, c3 = st.columns(3)
c1.metric("Bolagets fas", fas_nu, help="Dickinson (2011), utifrån tecknen på de tre kassaflödena")
c2.metric("Värdering", r["billig_dyr"]["omdome"] or "saknas")
c3.metric("Kvalitet (Piotroski)", f"{r['piotroski']['poang']} / {r['piotroski']['mojliga']}")

st.markdown(" ".join(f"{n}: {chip(b[k])}" for n, k in [
    ("Tillväxt", "tillvaxt"), ("Lönsamhet", "lonsamhet"), ("Skulder", "skulder"),
    ("Kassaflöde", "kassaflode"), ("Kapitalallokering", "kapital"), ("Värdering", "vardering"),
    ("Kvalitet", "kvalitet")]), unsafe_allow_html=True)

if not d["hist"].empty:
    st.line_chart(d["hist"]["Close"].iloc[-756:], height=220)

# ---------- Avsnitt 1–12 ----------

t, l, s, k, kap, u, val = (r[x] for x in ["tillvaxt", "lonsamhet", "skulder", "kassaflode", "kapital", "utdelning", "vardering"])
fv, ins, rk = r["forvantningar"], r["insiders"], r["risk"]

v1, v2 = st.columns(2)
with v1:
    avsnitt(1, "Bolagsöversikt", "Info", [
        ("Sektor / bransch", f"{info.get('sector', 'saknas')} / {info.get('industry', 'saknas')}"),
        ("Land", info.get("country", "saknas")),
        ("Börsvärde", big(g["mcap"], g["valuta"] or "")),
        ("Antal aktier", big(g["aktier"])),
        ("Anställda", num(info.get("fullTimeEmployees"), 0)),
    ])
with v2:
    lang = t["rev"]["max_ar"]
    avsnitt(2, "Tillväxt", b["tillvaxt"], [
        (f"Omsättning 1 / 3 / {lang} år", f"{pct(t['rev']['1'], sign=True)} / {pct(t['rev']['3'], sign=True)} / {pct(t['rev']['lang'], sign=True)}"),
        (f"Rörelseresultat 1 / 3 / {lang} år", f"{pct(t['ebit']['1'], sign=True)} / {pct(t['ebit']['3'], sign=True)} / {pct(t['ebit']['lang'], sign=True)}"),
        (f"Vinst per aktie 1 / 3 / {lang} år", f"{pct(t['eps']['1'], sign=True)} / {pct(t['eps']['3'], sign=True)} / {pct(t['eps']['lang'], sign=True)}"),
    ], notis=f"Yahoo ger normalt bara {lang + 1} årsrapporter, därför är längsta perioden {lang} år.")

v1, v2 = st.columns(2)
with v1:
    avsnitt(3, "Lönsamhet", b["lonsamhet"], [
        ("Bruttomarginal", pct(l["brutto"])), ("Rörelsemarginal", pct(l["rorelse"])),
        ("Nettomarginal", pct(l["netto"])), ("ROE", pct(l["roe"], 0)),
        ("ROIC", "ej meningsfullt (negativt kapital)" if l["ic_negativt"] else pct(l["roic"], 0)),
        ("Bruttolönsamhet (bruttovinst / tillgångar)", pct(l["bruttolons"])),
    ], notis="Mycket hög ROE/ROIC beror ofta på litet eget kapital efter återköp.", forskning="Novy-Marx (2013)")
with v2:
    avsnitt(4, "Skulder och finansiell styrka", b["skulder"], [
        ("Nettoskuld / EBITDA", num(s["nd_ebitda"], 2) + (" (nettokassa)" if (s["nd_ebitda"] or 0) < 0 else "")),
        ("Soliditet", pct(s["soliditet"])), ("Skuldsättningsgrad", num(s["de"], 2)),
        ("Räntetäckningsgrad", num(s["rantetackning"], 1)), ("Kassalikviditet", num(s["kassalikviditet"], 2)),
    ], forskning="Altman (1968)")

v1, v2 = st.columns(2)
with v1:
    flagga = (k["lager_g"] is not None and k["forsalj_g"] is not None and k["lager_g"] > k["forsalj_g"] + 0.2)
    avsnitt(5, "Kassaflöde och rörelsekapital", b["kassaflode"], [
        ("Kassaflöde från verksamheten", big(k["cfo"], V)), ("Fritt kassaflöde", big(k["fcf"], V)),
        ("FCF-marginal", pct(k["fcf_marg"])), ("Kassaflöde / nettoresultat", num(k["cfo_ni"], 2)),
        ("Investeringar / omsättning", pct(k["capex_rev"])),
        (f"Lager, förändring (försäljning {pct(k['forsalj_g'], 0, True)})", pct(k["lager_g"], 0, True) + (" – FLAGGA" if flagga else "")),
        ("Kundfordringar, förändring", pct(k["kund_g"], 0, True)),
    ], notis="Flagga: lagret växer mer än 20 procentenheter snabbare än försäljningen." if flagga else None,
        forskning="Sloan (1996)")
with v2:
    avsnitt(6, "Kapitalallokering", b["kapital"], [
        ("Förändring i antal aktier", pct(kap["aktier_g"], 1, True)),
        ("Återköp av aktier", big(kap["aterkop"], V)),
        ("Tillgångstillväxt", pct(kap["tillg_g"], 1, True)),
        ("Goodwill och immateriella / tillgångar", pct(kap["immat_andel"])),
    ], forskning="Pontiff & Woodgate (2008), Cooper, Gulen & Schill (2008)")

v1, v2 = st.columns(2)
with v1:
    avsnitt(7, "Utdelning och återköp", "Info", [
        ("Total aktieägaravkastning", pct(u["agaravk"])),
        ("Direktavkastning", pct(u["direkt"], 2) + (f" ({num(u['dps'], 2)} {g['valuta'] or ''}/år)" if u["dps"] else "")),
        ("Utdelningsandel", pct(u["andel"], 0)), ("Utdelningstillväxt 5 år", pct(u["dg5"], 1, True)),
    ], forskning="Boudoukh m.fl. (2007)")
with v2:
    avsnitt(8, "Värdering", b["vardering"], [
        ("P/E (12 mån)", num(val["pe"])), ("P/E framåt", num(val["pe_fram"])),
        ("P/S", num(val["ps"])), ("P/B", num(val["pb"])),
        ("EV/EBIT", num(val["ev_ebit"])), ("EV/EBITDA", num(val["ev_ebitda"])),
        ("Kassaflödesavkastning (FCF yield)", pct(val["fcf_yield"])),
    ], forskning="Fama & French (1992), Loughran & Wellman (2011)")

v1, v2 = st.columns(2)
with v1:
    avsnitt(9, "Förväntningar", None, [
        ("Senaste vinstöverraskning", pct(fv["overrask"], 1, True) +
         (f" ({num(fv['rapport_eps'], 2)} mot {num(fv['est_eps'], 2)})" if fv["rapport_eps"] is not None else "")),
        ("Prognos vinst per aktie, nästa år", num(fv["eps_fram"], 2)),
        ("Revidering EPS nästa kvartal, 1 mån", pct(fv["rev_1m"], 1, True)),
        ("Revidering EPS nästa kvartal, 3 mån", pct(fv["rev_3m"], 1, True)),
    ], forskning="Bernard & Thomas (1989)")
with v2:
    avsnitt(10, "Insiders och ägare", None, [
        ("Insiderköp / försäljningar, 12 mån", f"{ins['kop'] if ins['kop'] is not None else 'saknas'} / {ins['salj'] if ins['salj'] is not None else 'saknas'}"),
        ("Insiders ägande", pct(ins["insider_agande"])),
        ("Blankning, andel av fria aktier", pct(ins["blank_andel"])),
        ("Blankning, dagar att täcka", num(ins["dagar_tacka"])),
    ], notis="Insiderdata finns främst för amerikanska bolag. För svenska: se Finansinspektionens insynsregister.",
        forskning="Lakonishok & Lee (2001), Asquith, Pathak & Ritter (2005)")

v1, v2 = st.columns(2)
with v1:
    avsnitt(11, "Risk", None, [
        ("Beta", num(rk["beta"], 2)), ("Volatilitet, 1 år", pct(rk["vol"])),
        ("Största nedgång, 1 år", pct(rk["drawdown"])),
        ("52-veckors intervall", f"{num(rk['lag'], 2)} – {num(rk['hog'], 2)}"),
    ], notis="Beroende av enskilda produkter och länder kräver årsredovisningen – lägg till manuellt.",
        forskning="Frazzini & Pedersen (2014)")
with v2:
    alt, ben = r["altman"], r["beneish"]
    avsnitt(12, "Kvalitetspoäng", b["kvalitet"], [
        ("Piotroski F-score", f"{r['piotroski']['poang']} av {r['piotroski']['mojliga']} möjliga"),
        ("Altman Z-score", (num(alt["z"], 1) + (" (säker > 2,99)" if alt["z"] else "")) if alt.get("z") else "saknas"),
        ("Beneish M-score", (num(ben["m"], 2) + (" – VARNING" if ben["m"] > -1.78 else " (låg risk)")) if ben.get("m") is not None else "saknas"),
        ("Greenblatt: vinstavkastning (EBIT / EV)", pct(val["ebit_ev"])),
    ], notis=("Altman beräknad utan balanserade vinstmedel. " if alt.get("utan_re") else "") +
             "Altman är ursprungligen gjord för tillverkande bolag.",
        forskning="Piotroski (2000), Altman (1968), Beneish (1999), Greenblatt (2005)")
    with st.expander("Piotroskis nio test"):
        for namn, ok in r["piotroski"]["tester"]:
            st.write(("✓ " if ok else "✗ " if ok is False else "– ") + namn)

# ---------- 13. Fas ----------

with st.container(border=True):
    st.markdown("#### 13. Vilken fas befinner sig bolaget i?")
    if r["fas"]:
        st.dataframe(pd.DataFrame([{
            "År": f["ar"], "Fas": f["fas"],
            "Verksamheten": big(f["floden"][0], V), "Investeringar": big(f["floden"][1], V),
            "Finansiering": big(f["floden"][2], V)} for f in r["fas"]]), hide_index=True, width="stretch")
        st.caption("Läs fasen över flera år: ett enskilt år med avvikande investeringsflöde kan ge fel bild.")
    else:
        st.write("Kassaflödesdata saknas.")
    st.caption("Forskning: Dickinson (2011), Damodaran (2024)")

# ---------- 14. Billig eller dyr ----------

bd = r["billig_dyr"]
with st.container(border=True):
    st.markdown(f"#### 14. Är aktien billig eller dyr? {chip(bd['omdome'] or 'Saknas')}", unsafe_allow_html=True)
    a1, a2, a3 = st.columns(3)
    with a1:
        st.markdown("**Mot egen historik**")
        if bd["pe_snitt"]:
            st.write(f"P/E {num(val['pe'])} mot snitt {num(bd['pe_snitt'])} vid de senaste {len(r['hist_pe'])} årsboksluten "
                     f"({pct(bd['mot_historik'], 0, True)}).")
        else:
            st.write("saknas")
    with a2:
        st.markdown("**Mot jämförelsebolag**")
        peers = [p.strip().upper() for p in peers_txt.split(",") if p.strip()]
        if peers:
            rows = []
            for p in peers:
                try:
                    pr = F.analysera(ladda(p), wacc, tg, scen)
                    rows.append({"Bolag": p, "P/E": pr["vardering"]["pe"], "EV/EBIT": pr["vardering"]["ev_ebit"],
                                 "Rörelsemarginal": pr["lonsamhet"]["rorelse"]})
                except Exception:
                    rows.append({"Bolag": p, "P/E": None, "EV/EBIT": None, "Rörelsemarginal": None})
            pdf = pd.DataFrame(rows)
            st.dataframe(pdf.style.format({"P/E": "{:.1f}", "EV/EBIT": "{:.1f}", "Rörelsemarginal": "{:.1%}"}, na_rep="–"),
                         hide_index=True, width="stretch")
            med = pdf["P/E"].dropna().median()
            if pd.notna(med) and val["pe"]:
                st.write(f"Median P/E {num(med)} – aktien är {pct(val['pe'] / med - 1, 0, True)} mot den.")
        else:
            st.write("Fyll i jämförelsebolag i panelen till vänster.")
    with a3:
        st.markdown("**Kassaflödesvärdering**")
        if bd["dcf"]:
            for gr, x in bd["dcf"]:
                st.write(f"{pct(gr, 0)} tillväxt → {num(x, 0)} {V} per aktie")
            st.write(f"Omvänd DCF: kursen förutsätter **{pct(bd['implicit_g'])}** årlig FCF-tillväxt i 10 år.")
        else:
            st.write("Kräver positivt fritt kassaflöde.")
    if bd["intervall"]:
        st.info(f"Värdeintervall {num(bd['intervall'][0], 0)}–{num(bd['intervall'][1], 0)} {V} per aktie mot kursen "
                f"{num(g['pris'], 2)} {g['valuta'] or ''}. Avkastningskrav {pct(wacc)}, evig tillväxt {pct(tg)}.")
    if bd["omdome"] == "Billig" and r["piotroski"]["poang"] <= 4:
        st.warning("Möjlig värdefälla: billig aktie med låg kvalitetspoäng (Piotroski 2000).")
    st.caption("Forskning: Fama & French (1992), Mauboussin & Rappaport (Expectations Investing), Piotroski (2000)")
    st.caption("Mer detaljerat: välj vyn **Billig eller dyr?** högst upp.")

st.caption("Data från Yahoo Finance via yfinance – gratis, för eget bruk, utan garanti för korrekthet. "
           "Utbildning och analysverktyg, inte finansiell rådgivning.")
