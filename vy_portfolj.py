"""Gränssnittet för portföljen."""
import altair as alt
import pandas as pd
import streamlit as st

import data
import portfolj as P
import sokruta

GRON, GUL, ROD, BLA = "#0F766E", "#A16207", "#C2410C", "#1F4FE0"
PALETT = ["#1F4FE0", "#0F766E", "#A16207", "#C2410C", "#7C3AED", "#0891B2", "#DB2777", "#4D7C0F", "#9AA3B2", "#334155"]


def _sv(x, dec=0):
    return "–" if x is None or (isinstance(x, float) and pd.isna(x)) else \
        f"{x:,.{dec}f}".replace(",", " ").replace(".", ",").replace("-", "−")


def _pct(x, dec=1, sign=False):
    if x is None or pd.isna(x):
        return "–"
    s = _sv(x * 100, dec) + " %"
    return "+" + s if sign and x > 0 else s


@st.cache_data(ttl=900, show_spinner=False)
def _innehav_data(ticker):
    return data.hamta_innehav(ticker)


@st.cache_data(ttl=900, show_spinner=False)
def _fx(fran, till):
    return data.valutakurs(fran, till)


def _start_tabell():
    innehav = P.avkoda(st.query_params.get("p", ""))
    if not innehav:
        return pd.DataFrame({"Ticker": pd.Series(dtype=str), "Antal": pd.Series(dtype=float),
                             "Anskaffningskurs": pd.Series(dtype=float)})
    return pd.DataFrame([{"Ticker": h["ticker"], "Antal": h["antal"], "Anskaffningskurs": h["gav"]} for h in innehav])


def _ring(df, kol, titel):
    g = df.groupby(kol)["Värde"].sum().sort_values(ascending=False).reset_index()
    g["Andel"] = g["Värde"] / g["Värde"].sum()
    g["Etikett"] = g[kol] + " " + g["Andel"].map(lambda x: _pct(x, 0))
    ring = alt.Chart(g).mark_arc(innerRadius=60, outerRadius=110, stroke="#FFFFFF", strokeWidth=2).encode(
        theta=alt.Theta("Värde:Q"),
        color=alt.Color(f"{kol}:N", sort=list(g[kol]), scale=alt.Scale(range=PALETT),
                        legend=alt.Legend(title=None, orient="right", labelLimit=220)),
        tooltip=[alt.Tooltip(f"{kol}:N", title=titel), alt.Tooltip("Andel:Q", format=".1%")])
    st.markdown(f"**{titel}**")
    st.altair_chart(ring.properties(height=250), width="stretch")


def visa():
    st.title("Portfölj")
    st.caption("Fyll i dina innehav. Portföljen sparas i webbadressen – bokmärk sidan efter att du analyserat, "
               "så finns den kvar nästa gång. Du kan också ladda ner och ladda upp den som fil.")

    c1, c2 = st.columns([2, 1])
    namn = c1.text_input("Portföljens namn", value=st.query_params.get("namn", "Min portfölj"))
    bas = c2.selectbox("Visa värden i", ["SEK", "USD", "EUR"],
                       index=["SEK", "USD", "EUR"].index(st.query_params.get("bas", "SEK"))
                       if st.query_params.get("bas", "SEK") in ["SEK", "USD", "EUR"] else 0)

    st.markdown("**Lägg till innehav**")
    n = st.session_state.get("pf_sok_n", 0)
    rad = st.columns([3, 1, 1.3, 1], vertical_alignment="bottom")
    with rad[0]:
        vald = sokruta.valj_aktie(f"pf_sok_{n}", "Ticker eller bolagsnamn")
    ny_antal = rad[1].number_input("Antal aktier", min_value=0.0, step=1.0, format="%g", key=f"pf_antal_{n}")
    ny_gav = rad[2].number_input("Anskaffningskurs (valfri)", min_value=0.0, format="%.2f", key=f"pf_gav_{n}")
    lagg_till = rad[3].button("Lägg till", type="primary", width="stretch", disabled=not (vald and ny_antal > 0))
    if vald:
        st.caption(f"Valt: {sokruta.flagga(vald)} **{vald}**" + ("" if ny_antal > 0 else " – fyll i antal aktier"))

    st.markdown("**Innehav**")
    st.caption("Nya bolag läggs till via sökrutan ovan – där får du förslag medan du skriver. I tabellen kan du ändra antal "
               "och anskaffningskurs (per aktie, i aktiens egen valuta) eller kryssa i Ta bort.")
    if "pf_start" not in st.session_state:
        st.session_state["pf_start"] = _start_tabell()
    bas_tab = st.session_state["pf_start"].copy()
    if bas_tab.empty:
        st.caption("Inga innehav än – sök upp ett bolag ovan.")
    bas_tab.insert(0, "Bolag", bas_tab["Ticker"].map(lambda t: f"{sokruta.flagga(str(t))} {t}" if pd.notna(t) else ""))
    bas_tab["Ta bort"] = False
    redigerad = st.data_editor(
        bas_tab, num_rows="fixed", width="stretch", key="innehav_editor", hide_index=True,
        column_order=["Bolag", "Antal", "Anskaffningskurs", "Ta bort"],
        disabled=["Bolag"],
        column_config={
            "Bolag": st.column_config.TextColumn("Bolag", help="Lägg till nya bolag via sökrutan ovan."),
            "Antal": st.column_config.NumberColumn("Antal aktier", min_value=0.0, step=1.0, format="%g", required=True),
            "Anskaffningskurs": st.column_config.NumberColumn("Anskaffningskurs (valfri)", min_value=0.0, format="%.2f"),
            "Ta bort": st.column_config.CheckboxColumn("Ta bort", help="Kryssa i för att ta bort raden."),
        })
    if redigerad["Ta bort"].any():
        st.session_state["pf_start"] = redigerad[~redigerad["Ta bort"]][["Ticker", "Antal", "Anskaffningskurs"]] \
            .reset_index(drop=True)
        st.session_state.pop("innehav_editor", None)
        st.rerun()
    tab = redigerad[["Ticker", "Antal", "Anskaffningskurs"]]

    if lagg_till and vald and ny_antal > 0:
        ny_rad = pd.DataFrame([{"Ticker": vald, "Antal": float(ny_antal), "Anskaffningskurs": float(ny_gav) if ny_gav else None}])
        st.session_state["pf_start"] = pd.concat([tab, ny_rad], ignore_index=True)
        st.session_state.pop("innehav_editor", None)
        st.session_state["pf_sok_n"] = n + 1
        st.rerun()

    k1, k2 = st.columns([1, 1])
    uppladd = k2.file_uploader("Ladda upp portfölj (CSV)", type="csv", label_visibility="collapsed")
    if uppladd is not None and st.session_state.get("pf_fil") != (uppladd.name, uppladd.size):
        try:
            u = pd.read_csv(uppladd)
            ny = pd.DataFrame({"Ticker": u["Ticker"].astype(str).str.strip().str.upper(),
                               "Antal": pd.to_numeric(u["Antal"], errors="coerce"),
                               "Anskaffningskurs": pd.to_numeric(u["Anskaffningskurs"], errors="coerce")
                               if "Anskaffningskurs" in u else None})
            st.session_state["pf_start"] = ny.dropna(subset=["Antal"]).reset_index(drop=True)
            st.session_state["pf_fil"] = (uppladd.name, uppladd.size)
            st.session_state.pop("innehav_editor", None)
            st.rerun()
        except Exception:
            st.error("Kunde inte läsa filen. Den ska ha kolumnerna Ticker, Antal och (valfritt) Anskaffningskurs.")

    innehav = []
    for _, r in tab.iterrows():
        t = str(r.get("Ticker") or "").strip().upper()
        try:
            antal = float(r.get("Antal"))
        except (TypeError, ValueError):
            continue
        if t and antal > 0:
            gav = r.get("Anskaffningskurs")
            innehav.append({"ticker": t, "antal": antal, "gav": float(gav) if gav and pd.notna(gav) else None})

    if not innehav:
        st.info("Sök upp ett bolag ovan, fyll i antal aktier och klicka på Lägg till.")
        return

    k1.download_button("Ladda ner portföljen (CSV)", tab.to_csv(index=False).encode("utf-8"),
                       file_name=f"{namn or 'portfolj'}.csv", mime="text/csv", width="stretch")
    st.query_params.update({"vy": "portfolj", "p": P.koda(innehav), "namn": namn, "bas": bas})

    with st.spinner("Hämtar kurser, sektorer och utdelningar …"):
        info = {h["ticker"]: _innehav_data(h["ticker"]) for h in innehav}
        valutor = {P.normalisera_valuta(d["valuta"], None)[0] for d in info.values() if d and d["valuta"]}
        fx = {v: _fx(v, bas) for v in valutor if v and v != bas}

    df = P.tabell(innehav, info, fx, bas)
    fel = df[df["fel"]]["Ticker"].tolist() if "fel" in df else []
    if fel:
        st.warning("Hittade ingen data för: " + ", ".join(fel) + ". Kontrollera tickern (svenska aktier slutar på .ST).")
    ok = df[~df["fel"]].copy()
    if ok.empty:
        return
    total = float(ok["Värde"].sum())
    utd_ar = float(ok["Utdelning/år"].sum())
    total_serie, delserier = P.daglig_serie(innehav, info, fx, bas)
    rk = P.risk(df, total_serie, delserier)
    manad, per_aktie = P.utdelning_per_manad(innehav, info, fx, bas)

    st.subheader(namn)
    m = st.columns(4)
    m[0].metric("Totalt värde", f"{_sv(total)} {bas}")
    m[1].metric("Antal innehav", f"{len(ok)}")
    m[2].metric("Utdelning per år", f"{_sv(utd_ar)} {bas}", f"{_pct(utd_ar / total if total else None)} direktavkastning",
                delta_color="off")
    m[3].metric("Risk", f"{P.RISKNIVAER[rk['niva'] - 1]} ({rk['niva']}/5)")
    if ok["Anskaffning"].notna().any():
        a = ok.dropna(subset=["Anskaffning"])
        vinst = float(a["Värde"].sum() - a["Anskaffning"].sum())
        st.caption(f"Orealiserad vinst/förlust (för innehav med anskaffningskurs): {_sv(vinst)} {bas} "
                   f"({_pct(vinst / a['Anskaffning'].sum(), 1, True)}).")

    flikar = st.tabs(["Innehav", "Fördelning", "Risk", "Utdelning", "Tips"])

    with flikar[0]:
        vis = ok[["Namn", "Ticker", "Antal", "Kurs", "Valuta", "Värde", "Vikt", "Sektor", "Direktavkastning", "Vinst %"]].copy()
        for kol in ("Vikt", "Direktavkastning", "Vinst %"):
            vis[kol] = vis[kol] * 100
        vis.insert(0, "Land", vis["Ticker"].map(sokruta.flagga))
        st.dataframe(vis, hide_index=True, width="stretch", column_config={
            "Kurs": st.column_config.NumberColumn(format="%.2f"),
            "Värde": st.column_config.NumberColumn(f"Värde ({bas})", format="%.0f"),
            "Vikt": st.column_config.ProgressColumn("Vikt", format="%.1f %%", min_value=0, max_value=100),
            "Direktavkastning": st.column_config.NumberColumn(format="%.2f %%"),
            "Vinst %": st.column_config.NumberColumn("Vinst/förlust", format="%.1f %%"),
        })
        st.caption("Kurserna hämtas från Yahoo vid varje laddning (kan vara fördröjda ca 15 min). Utländska innehav räknas "
                   f"om till {bas} med dagens växelkurs.")
        if len(total_serie) > 30:
            s = total_serie.rename("värde").reset_index()
            s.columns = ["datum", "värde"]
            st.markdown("**Portföljens värde senaste året** (med dagens antal aktier)")
            st.altair_chart(alt.Chart(s).mark_area(color=BLA, opacity=0.12, line={"color": BLA}).encode(
                x=alt.X("datum:T", title=None), y=alt.Y("värde:Q", title=bas, scale=alt.Scale(zero=False)))
                .properties(height=220), width="stretch")

    with flikar[1]:
        k = st.columns(2)
        with k[0]:
            _ring(ok, "Sektor", "Sektor")
        with k[1]:
            _ring(ok, "Land", "Land")
        k = st.columns(2)
        with k[0]:
            _ring(ok, "Valuta", "Valuta")
        with k[1]:
            _ring(ok, "Ticker", "Innehav")

    with flikar[2]:
        niva = rk["niva"]
        farg = [GRON, GRON, GUL, ROD, ROD][niva - 1]
        steg = "".join(
            f"<div style='flex:1;text-align:center;padding:10px 4px;border-radius:8px;font-weight:600;"
            f"background:{farg if i + 1 == niva else '#F0F2F5'};color:{'#FFFFFF' if i + 1 == niva else '#4A5568'}'>"
            f"{n}</div>" for i, n in enumerate(P.RISKNIVAER))
        st.markdown(f"<div style='display:flex;gap:6px;margin:6px 0 12px'>{steg}</div>", unsafe_allow_html=True)
        motiv = f"Portföljens värde har svängt {_pct(rk['vol'], 0)} per år senaste året" if rk["vol"] is not None else \
            "För lite kurshistorik för att mäta svängningarna"
        if rk["skal"]:
            motiv += ", och risken dras upp eftersom " + " och ".join(rk["skal"])
        st.write(motiv + ".")
        r = st.columns(4)
        r[0].metric("Volatilitet, 1 år", _pct(rk["vol"], 0))
        r[1].metric("Största nedgång, 1 år", _pct(rk["drawdown"], 0))
        r[2].metric("Viktat beta", _sv(rk["beta"], 2))
        r[3].metric("Effektivt antal innehav", _sv(rk["effektivt_antal"], 1),
                    help="1 / summan av vikterna i kvadrat. 10 lika stora innehav ger 10; ett dominerande innehav drar ner talet.")
        if rk["korr_par"]:
            st.markdown("**Innehav som rör sig nästan likadant** (korrelation ≥ 0,8 senaste året)")
            for a, b, c in rk["korr_par"]:
                st.write(f"{a} och {b}: {_sv(c, 2)}")
        st.caption("Bedömningen: volatilitet under 10 % = mycket låg, 10–15 % = låg, 15–22 % = måttlig, 22–30 % = hög, "
                   "över 30 % = mycket hög. Ett innehav över 25 %, en sektor över 50 % eller färre än 5 innehav höjer ett "
                   "steg. Forskning: Markowitz (1952) om riskspridning, Statman (1987) om antal aktier.")

    with flikar[3]:
        mdf = pd.DataFrame({"Månad": P.MANADER, "Utdelning": manad})
        u = st.columns(3)
        u[0].metric("Per år", f"{_sv(utd_ar)} {bas}")
        u[1].metric("Per månad i snitt", f"{_sv(utd_ar / 12)} {bas}")
        u[2].metric("Direktavkastning", _pct(utd_ar / total if total else None, 2))
        st.altair_chart(alt.Chart(mdf).mark_bar(color=GRON, cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
            x=alt.X("Månad:N", sort=P.MANADER, title=None, axis=alt.Axis(labelAngle=0)),
            y=alt.Y("Utdelning:Q", title=bas),
            tooltip=[alt.Tooltip("Månad:N"), alt.Tooltip("Utdelning:Q", format=",.0f")]).properties(height=260),
            width="stretch")
        if per_aktie:
            tab_m = pd.DataFrame(per_aktie, index=P.MANADER).T
            tab_m = tab_m.loc[:, (tab_m != 0).any(axis=0)]
            st.dataframe(tab_m.round(0), width="stretch")
        st.caption("Månaderna utgår från när aktierna gick ex-utdelning de senaste 12 månaderna – själva utbetalningen "
                   "kommer ofta några dagar till veckor senare. Beloppen är före skatt och utan nya höjningar.")

    with flikar[4]:
        for rubrik, text in P.tips(df, rk, utd_ar, total, bas):
            st.markdown(f"**{rubrik}** – {text}")
        st.caption("Tipsen bygger på tumregler och forskning om riskspridning, inte på råd om enskilda aktier. "
                   "Gå igenom checklistan innan köp innan du ändrar något.")
