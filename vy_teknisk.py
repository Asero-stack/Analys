"""Vyn "Teknisk analys" för en enskild aktie."""
import html

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

import data
import indikatorer as I
import vardering as V

GRON, ROD, BLA, GUL, GRA = "#0F766E", "#C2410C", "#1F4FE0", "#A16207", "#9AA3B2"


def _pct(x, dec=1, sign=False):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "–"
    s = f"{x * 100:.{dec}f} %".replace(".", ",").replace("-", "−")
    return "+" + s if sign and x > 0 else s


def _sv(x, dec=2):
    return "–" if x is None else f"{x:,.{dec}f}".replace(",", " ").replace(".", ",").replace("-", "−")


@st.cache_data(ttl=3600, show_spinner=False)
def _index(ticker):
    hamta = getattr(data, "kurs_historik", None)
    return hamta(ticker) if hamta else pd.DataFrame()


def _rsi_text(v):
    if v >= 70:
        return "Överköpt (över 70)"
    if v <= 30:
        return "Översåld (under 30)"
    if v < 40:
        return "Svag – möjlig svacka att köpa i en upptrend"
    if v > 60:
        return "Stark"
    return "Neutral"


def _diagram(df, l, man):
    bit = df.iloc[-int(man * 21):].copy()
    c = df["Close"]
    bit["SMA 50"] = I.sma(c, 50).reindex(bit.index)
    bit["SMA 200"] = I.sma(c, 200).reindex(bit.index)
    bit["RSI"] = I.rsi(c).reindex(bit.index)
    bit = bit.reset_index()
    bit = bit.rename(columns={bit.columns[0]: "datum"})
    bit["farg"] = np.where(bit["Close"] >= bit["Open"], "upp", "ner")
    x = alt.X("datum:T", title=None)
    y_skala = alt.Scale(zero=False)
    bas = alt.Chart(bit).encode(x=x)
    farg = alt.Color("farg:N", scale=alt.Scale(domain=["upp", "ner"], range=[GRON, ROD]), legend=None)
    veke = bas.mark_rule().encode(y=alt.Y("Low:Q", title=None, scale=y_skala), y2="High:Q", color=farg)
    kropp = bas.mark_bar(size=max(1, int(500 / len(bit)))).encode(y="Open:Q", y2="Close:Q", color=farg,
                                                                  tooltip=[alt.Tooltip("datum:T", title="Datum"),
                                                                           alt.Tooltip("Open:Q", title="Öppning", format=".2f"),
                                                                           alt.Tooltip("High:Q", title="Högst", format=".2f"),
                                                                           alt.Tooltip("Low:Q", title="Lägst", format=".2f"),
                                                                           alt.Tooltip("Close:Q", title="Stängning", format=".2f")])
    ma = bit.melt("datum", value_vars=["SMA 50", "SMA 200"], var_name="Medelvärde", value_name="v").dropna()
    linjer = alt.Chart(ma).mark_line(strokeWidth=1.8).encode(
        x=x, y=alt.Y("v:Q", scale=y_skala), color=alt.Color("Medelvärde:N", scale=alt.Scale(domain=["SMA 50", "SMA 200"],
                                                                                           range=[BLA, GUL]),
                                                               legend=alt.Legend(title=None, orient="top")))
    nivaer = pd.DataFrame([{"y": v, "typ": "Stöd"} for v in l["stod"]] + [{"y": v, "typ": "Motstånd"} for v in l["mot"]])
    lager = [veke, kropp, linjer]
    if len(nivaer):
        lager.append(alt.Chart(nivaer).mark_rule(strokeDash=[6, 4], strokeWidth=1.5).encode(
            y="y:Q", color=alt.value(GRA), tooltip=["typ:N", alt.Tooltip("y:Q", format=".2f")]))
        lager.append(alt.Chart(nivaer).mark_text(align="left", dx=4, dy=-6, fontSize=11, color="#5B6577").encode(
            x=alt.value(0), y="y:Q", text="typ:N"))
    cd = I.candles(df, min(len(bit), 120))
    cd = cd[cd["monster"] != "Doji"]
    if len(cd):
        lager.append(alt.Chart(cd).mark_point(shape="triangle-up", filled=True, size=90, yOffset=14).encode(
            x="datum:T", y=alt.Y("kurs:Q", scale=y_skala),
            color=alt.Color("riktning:N", scale=alt.Scale(domain=["Positiv", "Negativ"], range=[GRON, ROD]), legend=None),
            tooltip=[alt.Tooltip("datum:T", title="Datum"), alt.Tooltip("monster:N", title="Mönster")]))
    kurs = alt.layer(*lager).properties(height=360)
    rsi = alt.layer(
        alt.Chart(bit).mark_line(color="#0E1726", strokeWidth=1.5).encode(x=x, y=alt.Y("RSI:Q", title="RSI",
                                                                                     scale=alt.Scale(domain=[0, 100]))),
        alt.Chart(pd.DataFrame({"y": [30, 70]})).mark_rule(strokeDash=[4, 4], color=GRA).encode(y="y:Q"),
    ).properties(height=120)
    st.altair_chart(alt.vconcat(kurs, rsi).resolve_scale(x="shared"), width="stretch")
    st.caption("Gröna/röda staplar = dagar med uppgång/nedgång. Blå linje = SMA 50, gul = SMA 200. Streckade linjer = "
               "närmaste stöd och motstånd. Trianglar = candle-mönster (grön positiv, röd negativ). RSI under 30 = "
               "översåld, över 70 = överköpt.")


def visa(d, g, r):
    df = d["hist"][["Open", "High", "Low", "Close"]].dropna().copy()
    idx = pd.DatetimeIndex(df.index)
    df.index = (idx.tz_localize(None) if idx.tz is not None else idx).normalize()
    if len(df) < 220:
        st.warning("För lite kurshistorik för teknisk analys (minst ca ett år behövs).")
        return
    l = I.lage(df)
    valuta = g["valuta"] or ""
    index_t = "^OMX" if d["ticker"].endswith(".ST") else "^GSPC"
    index_df = _index(index_t)

    # ---- Sammanfattning ----
    villkor = I.swing_filter(l)
    krav = villkor[:4]
    uppfyllda = sum(1 for _, ok, _ in krav if ok)
    try:
        va = V.analys(d, g, r["vardering"])
        vard = V.ZONER[va["zon"]] if va.get("zon") is not None else None
    except Exception:
        vard = None
    trend = I.STADIER.get(l["stadium"], "Okänt stadium")
    farg = GRON if uppfyllda == 4 else GUL if uppfyllda >= 2 else ROD
    lage_txt = "Köpläge enligt swing-systemet" if uppfyllda == 4 else f"{uppfyllda} av 4 villkor uppfyllda"
    delar = [trend, f"RSI {round(l['rsi'])}",
             f"{_pct(l['till_stod'], 1)} över närmaste stöd" if l["till_stod"] is not None else "inget stöd under kursen",
             f"{_pct(l['till_mot'], 1)} till motstånd" if l["till_mot"] is not None else "inget motstånd över kursen"]
    if vard:
        delar.append(f"värdering: {vard.lower()}")
    st.markdown(
        f"<div style='border:1px solid {farg};border-radius:16px;padding:18px 22px;margin:4px 0 16px;background:#FFFFFF'>"
        f"<div style='display:inline-block;background:{farg};color:#FFFFFF;font-weight:700;font-size:13px;padding:4px 12px;"
        f"border-radius:999px'>{html.escape(lage_txt.upper())}</div>"
        f"<div style='font-size:20px;font-weight:700;color:#0E1726;margin-top:10px'>{html.escape(' · '.join(delar))}</div></div>",
        unsafe_allow_html=True)

    m = st.columns(4)
    m[0].metric("Trend", trend.split(" – ")[1].capitalize() if " – " in trend else trend,
                help="Weinsteins stadier utifrån 150-dagars medelvärdet och dess lutning.")
    m[1].metric("Avstånd SMA 50 / SMA 200", f"{_pct(l['avst50'], 0, True)} / {_pct(l['avst200'], 0, True)}",
                help="Hur långt kursen ligger över (+) eller under (−) medelvärdena. Mer än ca 15 % över SMA 50 = har rusat.")
    m[2].metric("RSI (14)", f"{l['rsi']:.0f}", help=_rsi_text(l["rsi"]))
    m[3].metric("Närmaste stöd / motstånd", f"{_sv(l['stod'][0]) if l['stod'] else '–'} / {_sv(l['mot'][0]) if l['mot'] else '–'}")

    man = st.radio("Period", [3, 6, 12, 24], index=2, horizontal=True, format_func=lambda x: f"{x} mån",
                   label_visibility="collapsed")
    _diagram(df, l, man)

    # ---- Swing-systemet ----
    with st.container(border=True):
        st.markdown("#### Swing-systemet just nu")
        for namn, ok, forkl in villkor:
            st.markdown(f"{'✅' if ok else '❌'} **{namn}** – {forkl}")
        if l["stod"]:
            stop = l["stod"][0] * 0.98
            st.caption(f"Om du köper här: stop-loss ca {_sv(stop)} {valuta} ({_pct(stop / l['pris'] - 1, 1)}), "
                       + (f"mål vid motståndet {_sv(l['mot'][0])} ({_pct(l['till_mot'], 1, True)})." if l["mot"] else "inget motstånd i närheten."))
        st.caption("Systemet: trendfilter + inte rusat + nära stöd + RSI-svacka, candle som bekräftelse. Testa det historiskt i "
                   "Backtest innan du litar på det.")

    # ---- Är nyheterna inräknade? ----
    with st.container(border=True):
        st.markdown("#### Är nyheterna inräknade i kursen?")
        ig = r["billig_dyr"].get("implicit_g")
        hist_g = r["tillvaxt"]["rev"]["3"] if r["tillvaxt"]["rev"]["3"] is not None else r["tillvaxt"]["rev"]["1"]
        if ig is not None:
            jfr = ""
            if hist_g is not None:
                jfr = (f" Bolagets omsättning har vuxit {_pct(hist_g, 1, True)} per år de senaste åren – "
                       + ("kursen förutsätter **mer** än så: mycket gott är redan inräknat." if ig > hist_g + 0.02 else
                          "kursen förutsätter **mindre** än så: förväntningarna är lågt ställda." if ig < hist_g - 0.02 else
                          "ungefär i linje med kursens förväntningar."))
            st.markdown(f"**Vad kursen förutsätter:** ungefär {_pct(ig, 0)} årlig tillväxt i fritt kassaflöde i 10 år.{jfr}")
        rr = I.rapportreaktioner(df, d.get("rapportdatum"), index_df)
        if len(rr):
            st.markdown(f"**Så reagerade kursen på de senaste rapporterna** (mot {index_t.replace('^', '')}):")
            vis = pd.DataFrame({
                "Rapport": rr["datum"].dt.strftime("%Y-%m-%d"),
                "Överraskning": rr["overraskning"].map(lambda x: _pct(x, 1, True)),
                "Uppgång 20 d före": rr["upp_fore"].map(lambda x: _pct(x, 1, True)),
                "Reaktion": rr["reaktion"].map(lambda x: _pct(x, 1, True)),
                "20 d efter": rr["drift"].map(lambda x: _pct(x, 1, True)),
                "Tolkning": rr["tolkning"]})
            st.dataframe(vis, hide_index=True, width="stretch")
            inr = rr["tolkning"].str.contains("redan inräknat").mean()
            st.caption(f"I {_pct(inr, 0)} av rapporterna var nyheten redan inräknad. Stark uppgång före en rapport betyder "
                       "ofta att goda nyheter redan är prisade. Efter en positiv överraskning tenderar kursen att fortsätta "
                       "uppåt några veckor (Bernard & Thomas 1989) – marknaden hinner inte alltid räkna in allt direkt.")
        else:
            st.caption("Rapportdata saknas för den här aktien.")
        nl = I.nyhetslista(d.get("nyheter"), df, index_df)
        if len(nl):
            st.markdown("**Senaste nyheterna och kursens reaktion samma dag:**")
            for _, n in nl.iterrows():
                reak = "" if n["reaktion"] is None or n["reaktion"] != n["reaktion"] else \
                    f" · <b style='color:{GRON if n['reaktion'] > 0 else ROD}'>{_pct(n['reaktion'], 1, True)}</b> mot index"
                titel = html.escape(n["titel"])
                lank = n["lank"] if str(n["lank"]).startswith("https://") else ""
                titel_html = f"<a href='{html.escape(lank)}' target='_blank'>{titel}</a>" if lank else titel
                st.markdown(f"<div style='font-size:14px;margin:4px 0'>{n['datum']:%Y-%m-%d} · {titel_html} "
                            f"<span style='color:#5B6577'>({html.escape(n['kalla'])})</span>{reak}</div>",
                            unsafe_allow_html=True)
            st.caption("En stor reaktion betyder att nyheten inte var inräknad. Ingen reaktion betyder att den var väntad "
                       "– eller oviktig. Nyheter från Yahoo, oftast på engelska.")

    # ---- Candle-mönster ----
    with st.expander("Candle-mönster senaste 60 dagarna"):
        cd = I.candles(df, 60)
        if len(cd):
            st.dataframe(pd.DataFrame({"Datum": cd["datum"].dt.strftime("%Y-%m-%d"), "Mönster": cd["monster"],
                                       "Riktning": cd["riktning"]}).iloc[::-1], hide_index=True, width="stretch")
        else:
            st.write("Inga tydliga mönster.")
        st.caption("Använd candles som bekräftelse, inte som ensam signal – forskningen har inte hittat lönsamhet i dem på "
                   "egen hand (Marshall, Young & Rose 2006). Formationer som dubbelbotten och huvud-och-axlar kommer i en "
                   "senare version.")
