"""Fliken Strategier: välj en strategi och följ den steg för steg – i screeningen och för en enskild aktie."""
import html

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

import betyg as BT
import data
import marknader as M
import signalcenter as SC
import strategier as R

GRON, ROD, GUL, GRA, BLA = "#0F766E", "#B42318", "#A16207", "#9AA3B2", "#1F4FE0"
CSS = """<style>
.st-kort{border:1px solid #E2E5EB;border-radius:16px;padding:16px 20px;background:#FFFFFF;margin:4px 0 12px}
.st-kort h3{margin:0 0 4px;font-size:22px;color:#0E1726}
.st-steg{display:flex;gap:12px;align-items:flex-start;margin:14px 0 6px}
.st-steg .nr{flex:0 0 30px;height:30px;border-radius:999px;background:#0E1726;color:#FFFFFF;font-weight:800;
  display:flex;align-items:center;justify-content:center;font-size:14px}
.st-steg .r{font-size:18px;font-weight:800;color:#0E1726;line-height:30px}
.st-gate{border-radius:14px;padding:12px 16px;color:#FFFFFF;font-weight:700;margin:4px 0 8px}
.st-regel{font-size:13px;color:#303B4F;margin:2px 0}
</style>"""


def _pct(x, dec=1, sign=True):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "–"
    s = f"{x * 100:.{dec}f} %".replace(".", ",").replace("-", "−")
    return "+" + s if sign and x > 0 else s


def _sv(x, dec=2):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "–"
    return f"{x:,.{dec}f}".replace(",", " ").replace(".", ",").replace("-", "−")


def _steg(nr, rubrik):
    st.markdown(f"<div class='st-steg'><div class='nr'>{nr}</div><div class='r'>{html.escape(rubrik)}</div></div>", unsafe_allow_html=True)


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def _kurser_lang(tickers: tuple):
    return data.kurser_batch(tickers, period="10y")


@st.cache_data(ttl=3 * 3600, show_spinner=False)
def _kurser(tickers: tuple):
    return data.kurser_batch(tickers)


# ---------- Mina innehav (sparas i adressen, parametern rf) ----------

def _las_innehav():
    if "rf_innehav" not in st.session_state:
        rader = []
        for del_ in st.query_params.get("rf", "").split(","):
            x = del_.split(":")
            if len(x) >= 2 and x[0]:
                try:
                    rader.append({"Ticker": x[0], "Köppris": float(x[1]),
                                  "Köpdatum": pd.Timestamp(x[2]).date() if len(x) > 2 and x[2] else None})
                except Exception:
                    pass
        st.session_state["rf_innehav"] = rader
    return st.session_state["rf_innehav"]


def _spara_innehav(rader):
    st.session_state["rf_innehav"] = rader
    txt = ",".join(f"{r['Ticker']}:{r['Köppris']:g}:{r['Köpdatum'] or ''}" for r in rader)
    if txt:
        st.query_params["rf"] = txt
    else:
        st.query_params.pop("rf", None)


# ---------- Diagram ----------

def diagram(f: pd.DataFrame, antal=120, kopkurs=None, stopniva=None):
    bit = f.iloc[-antal:].reset_index().rename(columns={"index": "datum"})
    bit = bit.rename(columns={bit.columns[0]: "datum"})
    x = alt.X("datum:T", title=None)
    ys = alt.Scale(zero=False)
    lager = [alt.Chart(bit).mark_line(color="#0E1726", strokeWidth=1.8).encode(
                 x=x, y=alt.Y("close:Q", title="Kurs", scale=ys),
                 tooltip=[alt.Tooltip("datum:T", title="Datum"), alt.Tooltip("close:Q", title="Stängning", format=".2f"),
                          alt.Tooltip("lage:Q", title="Läge", format=".1f")]),
             alt.Chart(bit).mark_line(color=BLA, strokeWidth=1.3, strokeDash=[5, 3]).encode(x=x, y=alt.Y("ma:Q", scale=ys))]
    m = bit.dropna(subset=["signal"])
    if len(m):
        m = m.assign(typ=m["signal"].map({"köp": "Köp", "sälj": "Sälj"}))
        for typ, form, farg, dy in (("Köp", "triangle-up", GRON, 14), ("Sälj", "triangle-down", ROD, -14)):
            d = m[m["typ"] == typ]
            if len(d):
                lager.append(alt.Chart(d).mark_point(shape=form, filled=True, size=120, color=farg, yOffset=dy).encode(
                    x="datum:T", y=alt.Y("close:Q", scale=ys),
                    tooltip=[alt.Tooltip("datum:T", title="Datum"), alt.Tooltip("typ:N", title="Signal"),
                             alt.Tooltip("lage:Q", title="Läge", format=".1f")]))
    nivaer = []
    if kopkurs:
        nivaer.append({"y": kopkurs, "typ": "Köppris"})
    if stopniva:
        nivaer.append({"y": stopniva, "typ": "Stop loss"})
    if nivaer:
        nd = pd.DataFrame(nivaer)
        lager.append(alt.Chart(nd).mark_rule(strokeDash=[6, 4], strokeWidth=1.5).encode(
            y="y:Q", color=alt.Color("typ:N", scale=alt.Scale(domain=["Köppris", "Stop loss"], range=[GRA, ROD]),
                                     legend=alt.Legend(title=None, orient="top"))))
    kurs = alt.layer(*lager).properties(height=300)
    gr = pd.DataFrame({"y": [R.STRATEGIER["Rekylfångaren"]["kop"], R.STRATEGIER["Rekylfångaren"]["salj"]], "typ": ["Köp under 4,5", "Sälj från 95"]})
    lg = alt.layer(
        alt.Chart(bit).mark_area(color="#C7D2FE", opacity=0.5, line={"color": "#5B3CC4"}).encode(
            x=x, y=alt.Y("lage:Q", title="Läge 0–100", scale=alt.Scale(domain=[0, 100]))),
        alt.Chart(gr).mark_rule(strokeDash=[4, 3]).encode(y="y:Q", color=alt.Color("typ:N", scale=alt.Scale(
            domain=["Köp under 4,5", "Sälj från 95"], range=[GRON, ROD]), legend=alt.Legend(title=None, orient="top")))
    ).properties(height=140)
    st.altair_chart(alt.vconcat(kurs, lg).resolve_scale(color="independent"), use_container_width=True)


# ---------- Gemensamma delar ----------

def _strategikort(namn, version):
    S = R.STRATEGIER[namn]
    st.markdown(f"<div class='st-kort'><h3>{S['ikon']} {html.escape(namn)}</h3>"
                f"<div style='font-size:15px;color:#303B4F'>{html.escape(S['kort'])}</div>"
                f"<div style='font-size:13px;color:#5B6577;margin-top:6px'>{html.escape(S['ide'])}</div>"
                f"<div style='font-size:13px;color:#5B3CC4;font-weight:700;margin-top:6px'>{version}: "
                f"{html.escape(S['versioner'][version]['text'])}</div></div>", unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1.expander("Reglerna steg för steg"):
        for i, (r, t) in enumerate(S["regler"], 1):
            st.markdown(f"**{i}. {r}** – {t}")
        st.markdown(f"**Signalen:** {S['formel']} Köp under 4,5 · Sälj från 95 · mellan = ingen ny signal. "
                    "Efter ett köp krävs ett sälj innan nästa köp räknas som nytt. Är alla 8 kurser lika räknas ingen signal.")
        st.caption("Ingen fast vinstnivå och inget bestämt antal dagar – bara säljsignal eller stop loss. Sälj bara aktier du äger.")
    with c2.expander("Varför kan det fungera? Forskning och risker"):
        for t in S["forskning"]:
            st.markdown(f"- {t}")
        st.caption(S["original"])


def _version(key):
    try:
        v = st.segmented_control("Version", list(R.STRATEGIER["Rekylfångaren"]["versioner"]), default="Daglig", key=key,
                                 label_visibility="collapsed")
        return v or "Daglig"
    except Exception:
        return st.radio("Version", ["Daglig", "Veckovis"], horizontal=True, key=key + "_r", label_visibility="collapsed")


def _gate(it, indexnamn):
    if it is None:
        st.markdown(f"<div class='st-gate' style='background:{GRA}'>Börstrend okänd – indexdata saknas för {html.escape(indexnamn)}. "
                    f"Kontrollera trenden själv innan nya köp.</div>", unsafe_allow_html=True)
        return True
    if it["positiv"]:
        st.markdown(f"<div class='st-gate' style='background:{GRON}'>✅ {html.escape(indexnamn)} är i positiv trend – nya köp är tillåtna. "
                    f"<span style='font-weight:500'>Index {_pct(it['avst'])} mot MA 100 ({it['datum']:%Y-%m-%d}).</span></div>",
                    unsafe_allow_html=True)
    else:
        st.markdown(f"<div class='st-gate' style='background:{ROD}'>⛔ {html.escape(indexnamn)} är i negativ trend – inga nya köp. "
                    f"<span style='font-weight:500'>Index {_pct(it['avst'])} mot MA 100. Behåll innehav tills säljsignal eller stop loss.</span></div>",
                    unsafe_allow_html=True)
    return it["positiv"]


def _index_for(t, standard_idx):
    import vy_screening as VS
    m = M.marknad_for(t)
    if m:
        _, s = VS._marknadsindex(m)
        if s is not None and len(s):
            return s
    return standard_idx if standard_idx is not None else VS._index(BT.indexkod(t))


# ---------- Fliken i screeningen ----------

def flik(marknad, tickers, namnkarta, kurser, idx, indexnamn, listor):
    import vy_screening as VS
    st.markdown(CSS, unsafe_allow_html=True)
    namn = VS._segment("Strategi", list(R.STRATEGIER), "str_val")
    st.caption("Välj strategi. Fler strategier läggs till här efter hand.")
    S = R.STRATEGIER[namn]
    version = _version("str_version")
    _strategikort(namn, version)
    platser = S["platser"]
    namn_for = lambda t: namnkarta.get(t) or M.namn(t) or t

    # Stockholm: guiden använder hela börsen (OMXSPI) – både som index och som aktielista
    if marknad == "Stockholm" or indexnamn.startswith("OMXS"):
        s = VS._index("^OMXSPI")
        if s is not None and len(s) > 150:
            idx, indexnamn = s, "OMXSPI (Stockholmsbörsens breda index)"
    if marknad == "Stockholm":
        reg = SC.register()
        alla = reg.lista_symboler("OMXSPI") if reg else {}
        kalla = "din Signalcenter-export" if alla else "egen lista"
        alla = alla or M.STOCKHOLM_ALLA
        hela = st.toggle(f"Hela Stockholmsbörsen – OMXSPI: Large, Mid och Small Cap ({len(alla)} aktier, {kalla})",
                         value=True, key="str_hela")
        if hela:
            medl = tuple(sorted(alla))
            with st.spinner(f"Hämtar kurser för {len(medl)} aktier …"):
                kurser = {**kurser, **_kurser(medl)}
            tickers = [t for t in alla if t in kurser]
            namnkarta = {**alla, **namnkarta}
            st.caption(f"{len(tickers)} av {len(alla)} aktier har kursdata. First North ingår inte – det gör inte OMXSPI heller.")
        else:
            st.caption("Bara Large och Mid Cap – strategin hittar då färre köpsignaler än i guiden.")

    # 1. Sälj-kontroll
    _steg(1, "Kontrollera först vad som ska säljas")
    innehav = _las_innehav()
    st.caption("Skriv in dina innehav i strategin (ticker som i Yahoo, t.ex. VOLV-B.ST, och verkligt köppris). "
               "Listan sparas i adressen – bokmärk sidan.")
    if "rf_bas" not in st.session_state:
        bas = pd.DataFrame(innehav or [], columns=["Ticker", "Köppris", "Köpdatum"])
        bas["Ticker"] = bas["Ticker"].astype(str)
        bas["Köppris"] = pd.to_numeric(bas["Köppris"], errors="coerce").astype(float)
        bas["Köpdatum"] = pd.to_datetime(bas["Köpdatum"], errors="coerce")
        st.session_state["rf_bas"] = bas
    red = st.data_editor(st.session_state["rf_bas"], num_rows="dynamic",
                         key="str_innehav_ed", width="stretch",
                         column_config={"Ticker": st.column_config.TextColumn(required=True),
                                        "Köppris": st.column_config.NumberColumn(min_value=0.0, format="%.2f", required=True),
                                        "Köpdatum": st.column_config.DateColumn(help="Valfritt. Säljsignaler före köpdatumet räknas inte.")})
    nya = []
    for _, r in red.iterrows():
        t = str(r.get("Ticker") or "").strip().upper()
        try:
            p = float(r.get("Köppris"))
        except Exception:
            p = None
        if t and p and p > 0:
            d = r.get("Köpdatum")
            nya.append({"Ticker": t, "Köppris": p, "Köpdatum": None if d is None or pd.isna(d) else pd.Timestamp(d).date()})
    if nya != innehav:
        _spara_innehav(nya)
    beh_kvar, salj = [], []
    if nya:
        saknade = tuple(t["Ticker"] for t in nya if t["Ticker"] not in kurser)
        extra = _kurser(saknade) if saknade else {}
        tab = []
        for h in nya:
            df = kurser.get(h["Ticker"], extra.get(h["Ticker"]))
            a = R.innehav_status(df, h["Köppris"], version, namn, h["Köpdatum"]) if df is not None else None
            if a is None:
                tab.append({"Aktie": h["Ticker"], "Beslut": "⚪ Data saknas", "Orsak": "Kontrollera tickern"})
                beh_kvar.append(h["Ticker"])
                continue
            (salj if a["beslut"] == "Sälj" else beh_kvar).append(h["Ticker"])
            tab.append({"Aktie": f"{namn_for(h['Ticker'])} ({h['Ticker']})", "Beslut": ("🔴 Sälj" if a["beslut"] == "Sälj" else "🟢 Behåll"),
                        "Orsak": a["orsak"], "Kurs": a["pris"], "Köppris": h["Köppris"], "Avkastning": a["avk"] * 100,
                        "Stop loss": a["stopniva"], "Läge": a["lage"]})
        st.dataframe(pd.DataFrame(tab), hide_index=True, width="stretch",
                     column_config={"Kurs": st.column_config.NumberColumn(format="%.2f"), "Köppris": st.column_config.NumberColumn(format="%.2f"),
                                    "Avkastning": st.column_config.NumberColumn(format="%+.1f %%"),
                                    "Stop loss": st.column_config.NumberColumn(format="%.2f"),
                                    "Läge": st.column_config.NumberColumn(format="%.1f", help="0 = lägsta, 100 = högsta stängningen senaste 8 perioderna")})
        if salj:
            st.warning(f"Sälj vid nästa öppning: {', '.join(salj)}. Säljer du inte, räkna om lediga platser.")
    else:
        st.info("Inga innehav inlagda – alla 8 platser räknas som lediga.")

    # 2. Lediga platser
    _steg(2, "Räkna lediga platser")
    lediga = max(0, platser - len(beh_kvar))
    k = st.columns(3)
    VS._kpi(k[0], "Innehav som ligger kvar", f"{len(beh_kvar)} av {platser}", "efter planerade försäljningar")
    VS._kpi(k[1], "Lediga platser", lediga, "inga köp om 0")
    VS._kpi(k[2], "Planerade försäljningar", len(salj), "säljs vid nästa öppning")

    # 3. Börstrend
    _steg(3, "Kontrollera hur börsen går")
    if marknad in M.MARKNADER or idx is not None:
        it = R.index_trend(idx, S["trend_ma"], version) if idx is not None else None
        tillatet = _gate(it, indexnamn)
    else:
        st.caption("Blandad lista – börstrenden kontrolleras per aktie mot dess egen marknad.")
        tillatet = True

    # 4–5. Köpkandidater
    _steg(4, "Aktier med ny köpsignal – prioriterade efter största fall")
    bakat = st.toggle("Visa även köpsignaler de senaste 5 perioderna (om du missat en kontroll)", key="str_bakat")
    with st.spinner("Räknar signaler …"):
        res = []
        for t in tickers:
            a = R.analysera(kurser.get(t), version, namn)
            if a is None:
                continue
            a["ticker"] = t
            if marknad not in M.MARKNADER and idx is None:
                itt = R.index_trend(_index_for(t, None), S["trend_ma"], version)
                a["index_ok"] = True if itt is None else itt["positiv"]
            else:
                a["index_ok"] = tillatet
            res.append(a)
    if not res:
        st.error("Kunde inte räkna signaler – kursdata saknas.")
        return
    ny_kop = [a for a in res if a["kop_ok"]]
    kand = ny_kop if not bakat else [a for a in res if a["senaste_signal"] == "köp" and (a["dagar_sedan"] or 0) <= 5
                                     and a["trend"] and a["pris"] >= S["minpris"]]
    kand = sorted([a for a in kand if a["ticker"] not in beh_kvar], key=lambda a: a["roc"] if a["roc"] is not None else 0)
    k = st.columns(4)
    VS._kpi(k[0], "Nya köpsignaler i dag", sum(1 for a in res if a["ny_idag"] == "köp"), f"av {len(res)} aktier")
    VS._kpi(k[1], "Klarar alla köpkrav", len(ny_kop), "signal + aktien i upptrend + kurs ≥ 1")
    VS._kpi(k[2], "Nya säljsignaler i dag", sum(1 for a in res if a["ny_idag"] == "sälj"), "gäller bara om du äger aktien")
    VS._kpi(k[3], "Aktier i upptrend", f"{sum(a['trend'] for a in res) / len(res) * 100:.0f} %".replace(".", ","), "över MA 100")
    st.write("")
    datum = max(a["datum"] for a in res)
    if kand:
        rader = []
        plats = 0
        for a in kand:
            far = a["index_ok"] and plats < lediga and (a["ny_idag"] == "köp")
            plats += 1 if far else 0
            rader.append({"Prio": "✅ Får plats" if far else ("⛔ Börsen negativ" if not a["index_ok"] else
                                                             ("⏳ Äldre signal" if a["ny_idag"] != "köp" else "– Ingen plats")),
                          "Aktie": f"{namn_for(a['ticker'])} ({a['ticker']})", "Kurs": a["pris"], "5d ROC": a["roc"], "Läge": a["lage"],
                          "Signal": f"{a['senaste_datum']:%Y-%m-%d}", "Över MA 100": _pct(a["pris"] / a["ma"] - 1) if a["ma"] else "–"})
        df = pd.DataFrame(rader)
        st.caption(f"Kontrolldag {datum:%Y-%m-%d}. Lägst 5d ROC (störst fall senaste 5 perioderna) först. "
                   f"De {lediga} översta med ny signal får plats.")
        val = VS._valj_rad(df, {"Kurs": st.column_config.NumberColumn(format="%.2f"),
                                "5d ROC": st.column_config.NumberColumn(format="%+.2f %%", help="100 × (kurs / kursen 5 perioder sedan − 1)"),
                                "Läge": st.column_config.NumberColumn(format="%.1f")}, "str_kand")
        vald = kand[val[0]] if val else kand[0]
    else:
        st.info("Ingen aktie klarar köpkraven på kontrolldagen. Det är normalt – strategin väntar på nästa svacka.")
        vald = None
        nara = sorted([a for a in res if a["trend"] and a["lage"] is not None and a["lage"] < 20 and a["senaste_signal"] != "köp"],
                      key=lambda a: a["lage"])[:15]
        if nara:
            st.markdown("**Nära köpläge** (upptrend, läge under 20 – kan ge köpsignal kommande dagar)")
            st.dataframe(pd.DataFrame([{"Aktie": f"{namn_for(a['ticker'])} ({a['ticker']})", "Kurs": a["pris"], "Läge": a["lage"],
                                        "5d ROC": a["roc"]} for a in nara]), hide_index=True, width="stretch",
                         column_config={"Kurs": st.column_config.NumberColumn(format="%.2f"), "Läge": st.column_config.NumberColumn(format="%.1f"),
                                        "5d ROC": st.column_config.NumberColumn(format="%+.2f %%")})

    # 6. Order
    _steg(5, "Planera order till nästa öppning")
    c1, c2 = st.columns([1, 2])
    kapital = c1.number_input("Strategins kapital (kr)", 0, 100_000_000, 80_000, 5_000, key="str_kapital")
    stopf = S["versioner"][version]["stop"]
    if vald is not None and kapital:
        belopp, antal, kostnad = R.orderstorlek(kapital, vald["pris"], platser)
        c2.markdown(f"**{html.escape(namn_for(vald['ticker']))}**: 1/8 = **{_sv(belopp, 0)} kr** → cirka **{antal} aktier** "
                    f"för {_sv(kostnad, 0)} kr inkl. 0,05 % courtage (räknat på senaste stängning {_sv(vald['pris'])} – "
                    f"öppningskursen är okänd). Stop loss blir {stopf * 100:.0f} % av ditt verkliga köppris, "
                    f"cirka **{_sv(vald['pris'] * stopf)}**.")
    else:
        c2.caption("Välj en kandidat i tabellen ovan så räknas antal aktier och stoppnivå ut.")
    st.caption("Resten av pengarna ligger kvar i kassan. Undvik belåning. Skriv upp verkligt köppris och lägg in det under steg 1.")

    # Detaljer
    visa = vald or (sorted(res, key=lambda a: a["lage"] if a["lage"] is not None else 999)[0])
    st.divider()
    st.markdown(f"#### {html.escape(namn_for(visa['ticker']))} ({visa['ticker']}) – signaler och läge")
    diagram(visa["serie"], 120 if version == "Daglig" else 80)
    c = st.columns(3)
    c[0].button("📄 Aktieanalys", key="str_oppna", on_click=VS._oppna, args=(visa["ticker"], "oversikt"))
    c[1].button("🎯 Strategin för aktien", key="str_oppna2", on_click=VS._oppna, args=(visa["ticker"], "strategier"))
    with c[2]:
        VS._bevaka_knapp(visa["ticker"], listor, "str")

    # Historiskt test
    with st.expander("📊 Historiskt test på den här marknaden (10 år)"):
        st.caption("Följer reglerna exakt: 8 platser à 1/8, sälj före köp, köp och sälj på nästa öppning, 0,05 % courtage, "
                   "ingen skatt. Obs: dagens bolagslistor används bakåt, så bolag som avnoterats eller åkt ur listan saknas "
                   "(överlevnadsfel) – resultatet blir troligen för bra.")
        nyckel = (marknad, version, tuple(tickers))
        if st.button("▶ Kör historiskt test", key="str_bt"):
            st.session_state["str_bt_kor"] = nyckel
        if st.session_state.get("str_bt_kor") == nyckel:
            with st.spinner("Hämtar 10 års kurser och simulerar … (kan ta en minut)"):
                lang = _kurser_lang(tuple(tickers))
                bt = R.backtest(lang, idx, version, namn)
            _visa_backtest(bt, version, indexnamn)


def _visa_backtest(bt, version, indexnamn):
    import vy_screening as VS
    if not bt:
        st.error("För lite data för ett test.")
        return
    enhet = "dagar" if version == "Daglig" else "veckor"
    k = st.columns(4)
    VS._kpi(k[0], "Årlig avkastning", _pct(bt["cagr"]), f"{bt['start']:%Y-%m} – {bt['slut']:%Y-%m}")
    VS._kpi(k[1], "Största nedgång", _pct(bt["maxdd"]), "från topp till botten")
    VS._kpi(k[2], "Vinstaffärer", _pct(bt.get("vinstandel"), 0, False), f"{bt.get('per_ar') or 0:.0f} affärer per år".replace(".", ","))
    VS._kpi(k[3], "Snittinnehav", f"{bt.get('snittdagar') or 0:.0f} {enhet}",
            f"vinst {_pct(bt.get('snittvinst'))} · förlust {_pct(bt.get('snittforlust'))}")
    df = pd.DataFrame({"Strategin": bt["kurva"]})
    if "index_kurva" in bt:
        df[indexnamn.split(" (")[0]] = bt["index_kurva"]
    st.line_chart(df, height=280)
    st.caption(f"{bt['n_aktier']} aktier · {bt.get('stopp', 0)} stop loss · {bt['oppna']} öppna innehav i slutet · "
               f"totalt {_pct(bt['total'], 0)}" + (f" mot index {_pct(bt['index_total'], 0)}" if "index_total" in bt else "") +
               ". Historiska resultat är ingen garanti för framtida avkastning.")
    if len(bt["affarer"]):
        af = bt["affarer"].copy()
        af["Avkastning"] = af["Avkastning"] * 100
        st.dataframe(af.sort_values("Sålt", ascending=False).head(200), hide_index=True, width="stretch",
                     column_config={"Avkastning": st.column_config.NumberColumn(format="%+.1f %%"),
                                    "Köpkurs": st.column_config.NumberColumn(format="%.2f"),
                                    "Säljkurs": st.column_config.NumberColumn(format="%.2f"),
                                    "Köpt": st.column_config.DateColumn(), "Sålt": st.column_config.DateColumn()})


# ---------- Vyn i aktieanalysen ----------

def aktie(d, index_close):
    st.markdown(CSS, unsafe_allow_html=True)
    import vy_screening as VS
    namn = VS._segment("Strategi", list(R.STRATEGIER), "stra_val")
    S = R.STRATEGIER[namn]
    version = _version("stra_version")
    _strategikort(namn, version)
    t = d["ticker"]
    m = M.marknad_for(t)
    if m == "Stockholm":
        s = VS._index("^OMXSPI")
        if s is not None and len(s) > 150:
            index_close = s
    indexnamn = "OMXSPI" if m == "Stockholm" else (M.MARKNADER[m]["indexnamn"] if m else BT.indexkod(t))
    a = R.analysera(d["hist"], version, namn)
    if a is None:
        st.warning("För kort kurshistorik för strategin (kräver minst 110 perioder).")
        return
    it = R.index_trend(index_close, S["trend_ma"], version) if index_close is not None and len(index_close) else None
    if a["kop_ok"]:
        txt, farg = "KÖPSIGNAL I DAG – klarar aktiens köpkrav", GRON
    elif a["ny_idag"] == "köp":
        txt, farg = "Köpsignal i dag men aktien är inte i upptrend – inget köp", GUL
    elif a["ny_idag"] == "sälj":
        txt, farg = "SÄLJSIGNAL I DAG – sälj om du äger aktien", ROD
    elif a["senaste_signal"] == "köp":
        txt, farg = f"Inne i en köpsignal sedan {a['senaste_datum']:%Y-%m-%d} – behåll tills säljsignal eller stop", BLA
    else:
        txt, farg = "Ingen aktiv signal – vänta på nästa svacka", GRA
    st.markdown(f"<div class='st-gate' style='background:{farg};font-size:18px'>{html.escape(txt)}</div>", unsafe_allow_html=True)
    k = st.columns(4)
    VS._kpi(k[0], "Läge i intervallet", _sv(a["lage"], 1), "köp < 4,5 · sälj ≥ 95")
    VS._kpi(k[1], "Aktiens trend", "Positiv" if a["trend"] else "Negativ", f"{_pct(a['pris'] / a['ma'] - 1)} mot MA 100" if a["ma"] else "")
    VS._kpi(k[2], "Börsens trend", "–" if it is None else ("Positiv" if it["positiv"] else "Negativ"),
            indexnamn if it is None else f"{indexnamn} {_pct(it['avst'])} mot MA 100")
    VS._kpi(k[3], "5d ROC", _pct(None if a["roc"] is None else a["roc"] / 100, 2), "lägst prioriteras vid köp")
    if it is not None and not it["positiv"]:
        st.caption("⛔ Börsen är i negativ trend – strategin tillåter inga nya köp just nu.")
    st.write("")
    c1, c2 = st.columns([1, 2])
    kop = c1.number_input("Mitt köppris (valfritt)", 0.0, 1e7, 0.0, key="stra_kop", help="Visar stoppnivå och sälj/behåll.")
    if kop:
        h = R.innehav_status(d["hist"], kop, version, namn)
        c2.markdown(f"**{'🔴 Sälj' if h['beslut'] == 'Sälj' else '🟢 Behåll'}** – {html.escape(h['orsak'])}. "
                    f"Stop loss {_sv(h['stopniva'])} · avkastning {_pct(h['avk'])}.")
    diagram(a["serie"], 160 if version == "Daglig" else 100, kopkurs=kop or None,
            stopniva=(kop * S["versioner"][version]["stop"]) if kop else None)
    af = R.affarer_en_aktie(d["hist"], version, namn, index_close)
    st.markdown("#### Så har strategin fungerat i den här aktien")
    if af.empty:
        st.caption("Inga avslutade affärer i historiken.")
        return
    v = af[af["Avkastning"] > 0]
    k = st.columns(4)
    VS._kpi(k[0], "Affärer", len(af), f"{af['Köpt'].min():%Y} – {af['Sålt'].max():%Y}")
    VS._kpi(k[1], "Vinstaffärer", _pct(len(v) / len(af), 0, False), f"{int((af['Orsak'] == 'Stop loss').sum())} stop loss")
    VS._kpi(k[2], "Snitt per affär", _pct(af["Avkastning"].mean()), f"median {_pct(af['Avkastning'].median())}")
    VS._kpi(k[3], "Snittinnehav", f"{af['Dagar'].mean():.0f} {'dagar' if version == 'Daglig' else 'veckor'}", "inkl. courtage")
    af2 = af.copy()
    af2["Avkastning"] = af2["Avkastning"] * 100
    st.dataframe(af2.sort_values("Köpt", ascending=False), hide_index=True, width="stretch", height=260,
                 column_config={"Avkastning": st.column_config.NumberColumn(format="%+.1f %%"),
                                "Köpkurs": st.column_config.NumberColumn(format="%.2f"), "Säljkurs": st.column_config.NumberColumn(format="%.2f"),
                                "Köpt": st.column_config.DateColumn(), "Sålt": st.column_config.DateColumn()})
    st.caption("En aktie i taget, utan platsbegränsning och med börsfiltret. Ger en bild av hur signalen beter sig i aktien – "
               "inte hur hela strategin hade gått. Historik är ingen garanti.")
