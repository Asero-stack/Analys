"""Aktieanalys: Översikt, Lönsamhet, Värdering, Tillväxt, Finansiell styrka, Utdelning och Fair value.

Varje nyckeltal visas som staplar per kvartal, R12 eller år med en streckad snittlinje (röda staplar = negativt).
Siffrorna kommer från nyckeltal.py, betygen från betyg.py och värderingen från fairvalue.py.
"""
import html

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

import betyg as BT
import bedomning as B
import fairvalue as FV
import nyckeltal as N
import sokruta
import tv
import vardering as V
import vy_bedomning as VB
import vy_vardering as VV

BLA, ROD, GRON, GUL, GRA = "#4FA3DB", "#E0533D", "#0F766E", "#A16207", "#9AA3B2"
FLIKAR = ["Översikt", "Lönsamhet", "Värdering", "Tillväxt", "Finansiell styrka", "Utdelning", "Fair value"]
FREKVENS = {"Kvartal": "Q", "R12": "R12", "Årsvis": "Y"}
KOPPLING = {"Lönsamhet": ["Kvalitet", "Vinst"], "Värdering": ["Värdering"], "Tillväxt": ["Vinst"],
            "Finansiell styrka": ["Risk", "Kvalitet"], "Utdelning": ["Kvalitet"]}
UNDERRUBRIK = {
    "Lönsamhet": [("Marginaler", ["ebitda_m", "ebit_m", "pretax_m", "brutto_m"]),
                  ("Avkastning på kapital", ["roe", "roic", "roce", "kapoms"]),
                  ("Kassaflöde och vinstkvalitet", ["fcf_m", "cfo_ni", "netto_m"])],
    "Värdering": [("Multiplar", ["pe", "ps", "ev_ebit", "ev_ebitda"]), ("Fler mått", ["ev_s", "pb", "p_fcf", "peg"])],
    "Tillväxt": [("Försäljning och resultat", ["rev", "rev_g", "ebit", "ebit_g"]), ("Vinst per aktie", ["eps", "eps_g"])],
    "Finansiell styrka": [("Skulder", ["netdebt", "nd_eq", "nd_ebitda"]), ("Motståndskraft", ["soliditet", "kasslik", "rtack"])],
    "Utdelning": [("Utdelning", ["dps", "direkt", "andel"]), ("Antal aktier och återköp", ["aktier", "aterkop"])],
}


# ---------- Formatering ----------

def _sv(x, dec=1):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "–"
    return f"{x:,.{dec}f}".replace(",", " ").replace(".", ",").replace("-", "−")


def _pct(x, dec=1, sign=False):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "–"
    s = f"{x * 100:.{dec}f} %".replace(".", ",").replace("-", "−")
    return "+" + s if sign and x > 0 else s


def _belopp(x, valuta=""):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "–"
    a = abs(x)
    s = (_sv(x / 1e9, 1) + " mdr") if a >= 1e9 else (_sv(x / 1e6, 0) + " mn") if a >= 1e6 else _sv(x, 0)
    return s + (f" {valuta}" if valuta else "")


def fmt(x, typ):
    if typ == "pct":
        return _pct(x, 1)
    if typ == "x":
        return _sv(x, 2) if x is not None and abs(x) < 10 else _sv(x, 1)
    if typ == "belopp":
        return _belopp(x)
    return _sv(x, 2)


# ---------- Diagram ----------

def stapel(serie: pd.Series, nyckel: str, frek: str, hojd: int = 210):
    namn, _, typ, _, forkl = N.MATT[nyckel]
    s = serie.dropna()
    with st.container(border=True):
        st.markdown(f"**{namn}**", help=forkl)
        if s.empty:
            st.caption("Ingen data för perioden.")
            return
        df = pd.DataFrame({"period": [N.etikett(t, frek) for t in s.index], "varde": s.values})
        df["farg"] = np.where(df["varde"] < 0, ROD, BLA)
        df["text"] = [fmt(v, typ).replace(" mdr", "").replace(" mn", "") for v in df["varde"]]
        visa_text = len(df) <= 16
        bas = alt.Chart(df).encode(x=alt.X("period:N", sort=None, title=None, axis=alt.Axis(labelAngle=-45, labelFontSize=10)),
                                   y=alt.Y("varde:Q", title=None, axis=alt.Axis(format=".0%" if typ == "pct" else "~s", labelFontSize=10)))
        lager = bas.mark_bar(size=max(6, min(22, 300 // max(len(df), 1))), cornerRadiusTopLeft=2, cornerRadiusTopRight=2).encode(
            color=alt.Color("farg:N", scale=None),
            tooltip=[alt.Tooltip("period:N", title="Period"), alt.Tooltip("text:N", title=namn)])
        if visa_text:
            lager += bas.mark_text(dy=-7, fontSize=10, fontWeight="bold", color="#303B4F").transform_filter("datum.varde >= 0").encode(text="text:N")
            lager += bas.mark_text(dy=9, fontSize=10, fontWeight="bold", color="#303B4F").transform_filter("datum.varde < 0").encode(text="text:N")
        snitt = alt.Chart(pd.DataFrame({"y": [float(df["varde"].mean())]})).mark_rule(strokeDash=[4, 4], color="#6B7280").encode(y="y:Q")
        st.altair_chart((lager + snitt).properties(height=hojd), width="stretch")
        st.caption(f"Senast {fmt(float(s.iloc[-1]), typ)} · snitt {fmt(float(s.mean()), typ)}")


def rutnat(tab: pd.DataFrame, nycklar: list, frek: str, per_rad: int = 4):
    kol = st.columns(per_rad)
    for i, k in enumerate(nycklar):
        with kol[i % per_rad]:
            stapel(tab[k] if k in tab else pd.Series(dtype=float), k, frek)


# ---------- Betygskort ----------

def betygsrad(betyg: dict, faktorer=None):
    faktorer = faktorer or BT.FAKTORER
    kol = st.columns(len(faktorer))
    for k, f in zip(kol, faktorer):
        v = betyg.get(f, {}).get("varde")
        k.markdown(f"<div style='border:1px solid #E2E5EB;border-radius:12px;padding:10px 12px;background:#FFFFFF'>"
                   f"<div style='font-size:13px;color:#5B6577;font-weight:600'>{f}</div>"
                   f"<div style='font-size:20px;color:#E8A33D;letter-spacing:1px'>{BT.stjarnor(v)}</div>"
                   f"<div style='font-size:15px;font-weight:700;color:#0E1726'>{_sv(v, 1) if v is not None else 'saknas'}</div></div>",
                   unsafe_allow_html=True, help=BT.BESKRIVNING[f])


def betygsdetalj(betyg: dict, faktor: str, oppen=False):
    b = betyg.get(faktor, {})
    v = b.get("varde")
    with st.expander(f"{faktor}: {BT.stjarnor(v)} {_sv(v, 1) if v is not None else 'saknas'} – så räknas betyget", expanded=oppen):
        st.caption(BT.BESKRIVNING[faktor])
        rader = [{"Del": n, "Värde": txt, "Delbetyg": None if db is None else round(db, 1), "Vikt": f"{w:.0%}"}
                 for n, txt, db, w in b.get("delar", [])]
        if rader:
            st.dataframe(pd.DataFrame(rader), hide_index=True, width="stretch",
                         column_config={"Delbetyg": st.column_config.ProgressColumn(min_value=1, max_value=5, format="%.1f")})
        st.caption(f"Forskning: {BT.FORSKNING[faktor]}. Delbetyg 1–5 räknas fram med fasta trösklar (se betyg.py). "
                   "Delar som saknar data hoppas över.")


# ---------- Flikarna ----------

def _nasta_rapport(d):
    ed = d.get("rapportdatum")
    if ed is None or ed.empty:
        return None
    idx = pd.DatetimeIndex(ed.index)
    idx = idx.tz_localize(None) if idx.tz is not None else idx
    fram = idx[idx > pd.Timestamp.now()]
    return fram.min().date() if len(fram) else None


def flik_oversikt(d, g, r, betyg, tab_q):
    valuta = g["valuta"] or ""
    k1, k2 = st.columns([2.2, 1])
    with k1:
        tv.diagram(d["ticker"], hojd=560)
    with k2:
        stapel(tab_q["pe"] if "pe" in tab_q else pd.Series(dtype=float), "pe", "Q", hojd=170)
        stapel(tab_q["ps"] if "ps" in tab_q else pd.Series(dtype=float), "ps", "Q", hojd=170)
    info = d["info"]
    u = r["utdelning"]
    st.markdown(f"<div style='border:1px solid #E2E5EB;border-radius:12px;padding:10px 16px;background:#FFFFFF;font-size:15px;"
                f"display:flex;flex-wrap:wrap;gap:22px'>"
                f"<span><b>Börslista:</b> {BT.borslista(g)}</span>"
                f"<span><b>Sektor:</b> {html.escape(str(info.get('sector') or '–'))} / {html.escape(str(info.get('industry') or '–'))}</span>"
                f"<span><b>Börsvärde:</b> {_belopp(g.get('mcap'), valuta)}</span>"
                f"<span><b>Senaste rapport:</b> {pd.Timestamp(g['senaste_rapport']).date() if g['senaste_rapport'] is not None else '–'}</span>"
                f"<span><b>Nästa rapport:</b> {_nasta_rapport(d) or '–'}</span>"
                f"<span><b>Utdelning per aktie:</b> {_sv(u.get('dps'), 2)}</span>"
                f"<span><b>Direktavkastning:</b> {_pct(u.get('direkt'), 2)}</span></div>", unsafe_allow_html=True)

    st.markdown("#### Faktorbetyg")
    betygsrad(betyg)
    st.caption("Klicka på en faktor nedan för att se hur betyget räknas. Betygen är 1–5, högre är bättre (för Risk: lägre risk).")
    for f in BT.FAKTORER:
        betygsdetalj(betyg, f)

    st.markdown("#### Bolagets fas och vallgrav")
    st.markdown(VB.CSS, unsafe_allow_html=True)
    f5 = B.fas5(d, g, r)
    vg = B.vallgrav(d, g, r)
    t1, t2, t3 = st.tabs(["Fas", "Vallgrav", "Insiders och ägare"])
    with t1:
        VB.flik_fas(f5, g)
    with t2:
        VB.flik_vallgrav(vg, d["ticker"])
    with t3:
        ins = r["insiders"]
        st.dataframe(pd.DataFrame([
            ("Insiderköp senaste 12 mån", ins["kop"] if ins["kop"] is not None else "saknas"),
            ("Insiderförsäljningar senaste 12 mån", ins["salj"] if ins["salj"] is not None else "saknas"),
            ("Insiders ägande", _pct(ins["insider_agande"])),
            ("Blankade aktier av fritt flytande", _pct(ins["blank_andel"])),
            ("Dagar att täcka blankningen", _sv(ins["dagar_tacka"])),
        ], columns=["Nyckeltal", "Värde"]).astype(str), hide_index=True, width="stretch")
        st.caption("Insynsdata finns främst för amerikanska bolag. Svenska bolag: se FI:s insynsregister och blankningsregister. "
                   "Forskning: Lakonishok & Lee (2001), Cohen, Malloy & Pomorski (2012).")


def flik_matt(flik, d, g, r, betyg, tab, frek):
    for rubrik, nycklar in UNDERRUBRIK[flik]:
        st.markdown(f"#### {rubrik}")
        rutnat(tab, nycklar, frek)
    if flik == "Lönsamhet":
        with st.expander("Piotroskis nio test"):
            for namn, ok in r["piotroski"]["tester"]:
                st.write(("✓ " if ok else "✗ " if ok is False else "– ") + namn)
            st.caption("Piotroski (2000): 8–9 poäng = starkt, 0–3 = svagt.")
    if flik == "Värdering":
        a = V.analys(d, g, r["vardering"])
        if a.get("gr"):
            st.markdown(f"#### {a['val']['matt']} jämfört med de senaste 5 åren")
            VV._diagram(a, a["val"])
            st.caption(a["val"]["motiv"] + f" Idag {_sv(a['nu_multipel'])}× – zonen **{V.ZONER[a['zon']].lower()}**. "
                       "Zonerna är percentil 10, 30, 70 och 90 av aktiens egen historik.")
    if flik == "Tillväxt":
        st.markdown("#### Analytikernas prognoser")
        ep, op = d.get("eps_prognos"), d.get("oms_prognos")
        namn = {"0q": "Innevarande kvartal", "+1q": "Nästa kvartal", "0y": "Innevarande år", "+1y": "Nästa år"}
        rader = []
        for rad in ("0q", "+1q", "0y", "+1y"):
            e = ep.loc[rad] if ep is not None and not ep.empty and rad in ep.index else {}
            o = op.loc[rad] if op is not None and not op.empty and rad in op.index else {}
            rader.append({"Period": namn[rad], "Vinst per aktie": _sv(e.get("avg"), 2), "Vinsttillväxt": _pct(e.get("growth"), 0, True),
                          "Omsättning": _belopp(o.get("avg")), "Omsättningstillväxt": _pct(o.get("growth"), 0, True),
                          "Analytiker": _sv(e.get("numberOfAnalysts"), 0)})
        st.dataframe(pd.DataFrame(rader), hide_index=True, width="stretch")
        fv = r["forvantningar"]
        st.caption(f"Prognosändring vinst senaste 1 mån: {_pct(fv['rev_1m'], 1, True)}, 3 mån: {_pct(fv['rev_3m'], 1, True)}. "
                   f"Senaste rapport mot förväntan: {_pct(fv['overrask'], 1, True)}. Höjda prognoser är en positiv signal "
                   "(Chan, Jegadeesh & Lakonishok 1996).")
    if flik == "Finansiell styrka":
        alt_ = r["altman"]
        rk = r["risk"]
        st.markdown("#### Konkursrisk och kursrisk")
        c = st.columns(4)
        c[0].metric("Altman Z-score", _sv(alt_.get("z")), help="Över 2,99 = säker zon, under 1,81 = nödzon (Altman 1968). Gjord för tillverkande bolag.")
        c[1].metric("Volatilitet 1 år", _pct(rk["vol"], 0))
        c[2].metric("Största nedgång 1 år", _pct(rk["drawdown"], 0))
        c[3].metric("52-veckors intervall", f"{_sv(rk['lag'], 0)}–{_sv(rk['hog'], 0)}")
    st.markdown("#### Faktorbetyg för det här området")
    for f in KOPPLING.get(flik, []):
        betygsdetalj(betyg, f, oppen=True)


def flik_fair_value(d, g, r, betyg, wacc, tg):
    valuta = g["valuta"] or ""
    pris = g["pris"]
    metod = FV.metoder(d, g, r, wacc, tg)
    if not metod:
        st.warning("Det finns för lite data för att räkna fram ett fair value för den här aktien.")
        return
    s = FV.sammanvag(metod, pris, betyg["Fundamenta"]["varde"], betyg["Kvalitet"]["varde"])
    farg = {"Köp": GRON, "Bevaka": "#2F8F83", "Behåll": GUL, "Avstå": "#C2410C", "Sälj": "#B42318"}.get(s.get("omdome"), GRA)
    st.markdown(
        f"<div style='border:1px solid {farg};border-radius:16px;padding:20px 24px;background:#FFFFFF;margin-bottom:12px'>"
        f"<div style='font-size:13px;font-weight:700;color:#5B6577;letter-spacing:.06em'>FAIR VALUE</div>"
        f"<div style='font-size:34px;font-weight:800;color:#0E1726'>{_sv(s['mitt'], 0)} {html.escape(valuta)}"
        f" <span style='font-size:20px;color:{GRON if (s['uppsida'] or 0) >= 0 else ROD}'>{_pct(s['uppsida'], 0, True)}</span></div>"
        f"<div style='font-size:16px;color:#303B4F'>Intervall {_sv(s['lag'], 0)}–{_sv(s['hog'], 0)} · kurs {_sv(pris, 2)} "
        f"{'(inom intervallet)' if s['inom'] else ''}</div>"
        f"<div style='margin-top:12px;display:flex;gap:6px'>" +
        "".join(f"<div style='flex:1;text-align:center;padding:10px 4px;border-radius:10px;font-weight:700;"
                f"background:{farg if o == s['omdome'] else '#F3F1EC'};color:{'#FFFFFF' if o == s['omdome'] else '#8A8577'}'>{o}</div>"
                for o in FV.OMDOMEN) + "</div></div>", unsafe_allow_html=True)
    if s.get("varning"):
        st.warning(s["varning"])
    if g.get("valutavarning"):
        st.warning(f"Kursen är i {g['valuta']} men rapporterna i {g['rapportvaluta']}. Metoderna som bygger på rapporterna kan bli fel.")

    # Fotbollsplan: ett intervall per metod
    df = pd.DataFrame([{"Metod": m["namn"], "lag": m["lag"], "mitt": m["mitt"], "hog": m["hog"],
                        "typ": "Analytiker" if m.get("analytiker") else "Fundamental"} for m in metod])
    y = alt.Y("Metod:N", sort=None, title=None, axis=alt.Axis(labelLimit=260, labelFontSize=13))
    stg = alt.Chart(df).mark_bar(size=20, cornerRadius=4, opacity=0.8).encode(
        y=y, x=alt.X("lag:Q", title=f"Värde per aktie ({valuta})"), x2="hog:Q",
        color=alt.Color("typ:N", scale=alt.Scale(domain=["Fundamental", "Analytiker"], range=[BLA, "#9B7FD1"]), legend=alt.Legend(orient="bottom", title=None)),
        tooltip=[alt.Tooltip("Metod:N"), alt.Tooltip("lag:Q", format=",.0f", title="Lågt"), alt.Tooltip("mitt:Q", format=",.0f", title="Mitt"),
                 alt.Tooltip("hog:Q", format=",.0f", title="Högt")])
    mitt = alt.Chart(df).mark_tick(color="#0E1726", thickness=2, size=22).encode(y=y, x="mitt:Q")
    linjer = alt.Chart(pd.DataFrame({"x": [pris, s["mitt"]], "namn": ["Kurs", "Fair value"]})).mark_rule(strokeWidth=2).encode(
        x="x:Q", color=alt.Color("namn:N", scale=alt.Scale(domain=["Kurs", "Fair value"], range=[ROD, GRON]), legend=alt.Legend(orient="bottom", title=None)),
        strokeDash=alt.condition("datum.namn == 'Kurs'", alt.value([1, 0]), alt.value([6, 4])))
    st.altair_chart((stg + mitt + linjer).properties(height=48 * len(df) + 40).resolve_scale(color="independent"), width="stretch")
    st.caption("Varje stapel är ett intervall, strecket är mittvärdet. Röd linje = dagens kurs, grön streckad = sammanvägt fair value "
               "(median av de fundamentala metoderna, med analytikernas riktkurs invägd till 25 %).")

    st.markdown("#### Metoderna")
    st.dataframe(pd.DataFrame([{"Metod": m["namn"], "Lågt": _sv(m["lag"], 0), "Mitt": _sv(m["mitt"], 0), "Högt": _sv(m["hog"], 0),
                                "Mot kursen": _pct(m["mitt"] / pris - 1, 0, True), "Så räknas det": m["text"]} for m in metod]),
                 hide_index=True, width="stretch")
    ig = r["billig_dyr"].get("implicit_g")
    if ig is not None:
        hist_g = r["tillvaxt"]["rev"]["3"] if r["tillvaxt"]["rev"]["3"] is not None else r["tillvaxt"]["rev"]["1"]
        st.info(f"**Omvänd kassaflödesvärdering:** dagens kurs förutsätter att det fria kassaflödet växer cirka **{_pct(ig, 0)} per år** "
                f"i 10 år. Omsättningen har vuxit {_pct(hist_g, 0)} per år historiskt. Är det rimligt att bolaget klarar det?")
    if s.get("spridning") and s["spridning"] > 2.5:
        st.caption(f"Obs: metoderna spretar mycket (högsta mittvärdet är {s['spridning']:.1f} gånger det lägsta). Lita mer på intervallet än på en enskild siffra.")
    st.caption("Omdöme: Köp = minst 15 % uppsida och Fundamenta minst 3,5 · Bevaka = uppsida men svagare fundamenta, eller bra bolag nära fair value · "
               "Behåll = nära fair value · Avstå = mer än 10 % över fair value · Sälj = mer än 25 % över och svaga fundamenta. "
               "Analytikernas riktkurser brukar ligga för högt (Brav & Lehavy 2003, Bradshaw m.fl. 2013).")


def visa(d, g, r, flik, frek_namn, ar, wacc, tg, index_kurs=None):
    frek = FREKVENS[frek_namn]

    def sakert(f, *a, standard=None):
        try:
            return f(*a)
        except Exception as e:  # ett datafel i en del ska inte stoppa hela vyn
            st.warning(f"En del av analysen kunde inte räknas för den här aktien ({type(e).__name__}). "
                       "Det beror oftast på ofullständig data från Yahoo.")
            return standard
    s = sakert(lambda: BT.hjalptal(d, N.senaste(d)), standard={})
    betyg = sakert(BT.alla, d, g, r, s, index_kurs, standard={f: {"varde": None, "delar": []} for f in BT.FAKTORER})
    if flik == "Översikt":
        flik_oversikt(d, g, r, betyg, sakert(N.berakna, d, "Q", ar, standard=pd.DataFrame()))
    elif flik == "Fair value":
        flik_fair_value(d, g, r, betyg, wacc, tg)
    else:
        tab = sakert(N.berakna, d, frek, ar, standard=pd.DataFrame())
        if tab.empty:
            st.warning("Ingen rapportdata hittades för den här aktien.")
            return
        flik_matt(flik, d, g, r, betyg, tab, frek)
    if flik != "Fair value" and not d.get("sec"):
        st.caption("Yahoo har cirka 5 kvartal och 4 år med fullständiga rapporter. Vinst per aktie, P/E och utdelning går ungefär "
                   "10 år bakåt. För amerikanska bolag hämtas längre historik från SEC.")
    elif d.get("sec"):
        st.caption("Rapporthistoriken kompletteras med SEC EDGAR (amerikanska finansinspektionen).")
    return betyg
