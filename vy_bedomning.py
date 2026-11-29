"""Gränssnittet för bedömningen i åtta steg (vyn "Billig eller dyr?")."""
import html

import altair as alt
import pandas as pd
import streamlit as st

import bedomning as B
import vardering as V
from vy_vardering import _diagram, _matt_kort, _prisstege

GRON, GUL, ROD, BLA, GRA = "#0F766E", "#A16207", "#C2410C", "#1F4FE0", "#9AA3B2"
CSS = """
<style>
.pi-card{background:#FFFFFF;border:1px solid #E6E3DC;border-radius:16px;padding:20px 22px;margin:0 0 14px}
.pi-kick{font-size:12px;font-weight:700;letter-spacing:.08em;color:#5B6577;text-transform:uppercase;margin-bottom:6px}
.pi-h{font-size:30px;font-weight:800;line-height:1.15;margin:0 0 6px;color:#0E1726}
.pi-svar{font-size:20px;font-weight:700;margin:4px 0 2px}
.pi-txt{font-size:15px;line-height:1.55;color:#303B4F}
.pi-steps{display:flex;align-items:flex-start;position:relative;margin:8px 0 2px}
.pi-steps:before{content:"";position:absolute;left:10%;right:10%;top:15px;height:2px;background:#E2E5EB}
.pi-step{flex:1;text-align:center;position:relative;font-size:13px;color:#6B7280}
.pi-dot{width:30px;height:30px;border-radius:50%;margin:0 auto 6px;display:flex;align-items:center;justify-content:center;
 background:#F0F2F5;color:#6B7280;font-weight:700;font-size:13px;border:2px solid #FFFFFF}
.pi-row{display:flex;justify-content:space-between;align-items:center;padding:9px 0;border-top:1px solid #EEF0F3;font-size:15px}
.pi-pills{display:flex;gap:4px}
.pi-pill{width:22px;height:8px;border-radius:4px;background:#E6E3DC}
.pi-tre{display:flex;justify-content:space-around;margin:10px 0 12px}
.pi-tre div{text-align:center;font-size:13px;color:#6B7280}
.pi-ikon{width:38px;height:38px;border-radius:50%;margin:0 auto 4px;display:flex;align-items:center;justify-content:center;
 font-weight:800;background:#F3F4F6;color:#9AA3B2}
.pi-beslut{display:flex;gap:6px;margin:4px 0 14px}
.pi-beslut div{flex:1;text-align:center;padding:12px 4px;border-radius:10px;font-weight:700;background:#F3F1EC;color:#8A8577}
</style>
"""


def _e(x):
    return html.escape(str(x)) if x is not None else ""


def _sv(x, dec=1):
    return "–" if x is None else f"{x:,.{dec}f}".replace(",", " ").replace(".", ",").replace("-", "−")


def _pct(x, dec=1, sign=False):
    if x is None:
        return "–"
    s = _sv(x * 100, dec) + " %"
    return ("+" + s) if sign and x > 0 else s


def _belopp(x, valuta):
    if x is None:
        return "–"
    a = abs(x)
    s = _sv(x / 1e9, 1) + " mdr" if a >= 1e9 else _sv(x / 1e6, 1) + " mn" if a >= 1e6 else _sv(x, 0)
    return f"{s} {valuta}"


def _farg(betyg):
    return GRA if betyg is None else GRON if betyg >= 4 else GUL if betyg == 3 else ROD


def kort(inner):
    st.markdown(f"<div class='pi-card'>{inner}</div>", unsafe_allow_html=True)


def steg(etiketter, aktiv, farg=None):
    """Skala med fem steg där steget `aktiv` (1–5) är markerat."""
    farg = farg or _farg(aktiv)
    delar = []
    for i, e in enumerate(etiketter, start=1):
        if i == aktiv:
            dot = (f"<div class='pi-dot' style='background:{farg};color:#FFFFFF;width:40px;height:40px;"
                   f"margin-top:-5px;box-shadow:0 0 0 5px {farg}22'>{i}</div>")
            txt = f"<b style='color:{farg}'>{_e(e)}</b>"
        else:
            dot, txt = f"<div class='pi-dot'>{i}</div>", _e(e)
        delar.append(f"<div class='pi-step'>{dot}{txt}</div>")
    return f"<div class='pi-steps'>{''.join(delar)}</div>"


def piller(n, farg):
    return "<div class='pi-pills'>" + "".join(
        f"<div class='pi-pill' style='background:{farg if i < (n or 0) else '#E6E3DC'}'></div>" for i in range(5)) + "</div>"


def tre_val(alternativ, valt):
    """Tre svarsalternativ (dåligt, mellan, bra) där `valt` (0–2) är markerat."""
    ikoner = ["✗", "–", "✓"]
    farger = [ROD, GUL, GRON]
    delar = []
    for i, a in enumerate(alternativ):
        if i == valt:
            delar.append(f"<div><div class='pi-ikon' style='background:{farger[i]};color:#FFFFFF'>{ikoner[i]}</div>"
                         f"<b style='color:#0E1726'>{_e(a)}</b></div>")
        else:
            delar.append(f"<div><div class='pi-ikon'>{ikoner[i]}</div>{_e(a)}</div>")
    return f"<div class='pi-tre'>{''.join(delar)}</div>"


def _minidiagram(serie, farg, hojd=150, procent=False):
    df = pd.DataFrame(serie, columns=["år", "värde"])
    df["år"] = df["år"].astype(str)
    y = alt.Y("värde:Q", title=None, axis=alt.Axis(format="%" if procent else "~s"))
    bas = alt.Chart(df).encode(x=alt.X("år:N", sort=None, title=None, axis=alt.Axis(labelAngle=0)), y=y)
    ch = bas.mark_area(color=farg, opacity=0.12) + bas.mark_line(color=farg, strokeWidth=2.5, point=True)
    st.altair_chart(ch.properties(height=hojd), width="stretch")


# ---------- Flikarna ----------

def flik_bolaget(bo, g):
    valuta = g["rapportvaluta"] or g["valuta"] or ""
    rader = []
    for e, x in [("Sektor", bo["sektor"]), ("Bransch", bo["bransch"]), ("Land", bo["land"]),
                 ("Anställda", _sv(bo["anstallda"], 0) if bo["anstallda"] else None),
                 ("VD", bo["chef"]["namn"] if bo["chef"] else None)]:
        if x:
            rader.append(f"<div class='pi-row'><span>{e}</span><b>{_e(x)}</b></div>")
    kort("<div class='pi-kick'>Vad gör bolaget?</div>"
         f"<div class='pi-txt'>{_e(bo['beskrivning'] or 'Beskrivning saknas.')}</div>"
         "<div class='pi-txt' style='font-size:12px;color:#6B7280;margin-top:6px'>Beskrivningen kommer från Yahoo och är på engelska.</div>"
         + "".join(rader))
    kol = st.columns(2)
    for i, (rubrik, matt) in enumerate(bo["oversikt"].items()):
        rader = []
        for namn, x, typ in matt:
            v = _belopp(x, valuta) if typ == "belopp" else _pct(x, 1, typ == "%+") if typ.startswith("%") else (_sv(x) + "×" if x is not None else "–")
            rader.append(f"<div class='pi-row'><span>{namn}</span><b>{v}</b></div>")
        with kol[i % 2]:
            kort(f"<div class='pi-kick'>{rubrik}</div>{''.join(rader)}")
    st.caption("Intäkter per segment och geografi finns inte i gratisdatan – se bolagets årsredovisning.")


def flik_fas(f, g):
    valuta = g["rapportvaluta"] or g["valuta"] or ""
    k1, k2 = st.columns(2)
    with k1:
        svar = "Ja." if f["vaxer"] else "Nej."
        kort(f"<div class='pi-kick'>1 · Växer försäljningen?</div><div class='pi-svar'>"
             f"<span style='color:{GRON if f['vaxer'] else ROD}'>{svar}</span> {_pct(f['rev_cagr'], 0)} per år.</div>")
        _minidiagram(f["rev"], GRON)
    with k2:
        svar = "Ja." if f["lonsamt"] else "Nej."
        kort(f"<div class='pi-kick'>2 · Är bolaget lönsamt?</div><div class='pi-svar'>"
             f"<span style='color:{GRON if f['lonsamt'] else ROD}'>{svar}</span> Rörelseresultat "
             f"{_belopp(f['ebit'][-1][1] if f['ebit'] else None, valuta)}, marginal {_pct(f['marg'], 0)}.</div>")
        _minidiagram(f["ebit"], GRON if f["lonsamt"] else ROD)
    svar = "Ja." if f["aterfor"] else "Nej."
    forklaring = "Delar ut en stor del av vinsten." if f["aterfor"] else "Återinvesterar för tillväxt."
    kort(f"<div class='pi-kick'>3 · Delar bolaget ut pengar till ägarna?</div><div class='pi-svar'>"
         f"<span style='color:{GRON if f['aterfor'] else ROD}'>{svar}</span> {forklaring}</div>"
         f"<div class='pi-row'><span>Utdelning, 12 mån</span><b>{_belopp(f['utdelning'], valuta)}</b></div>"
         f"<div class='pi-row'><span>Återköp av aktier, 12 mån</span><b>{_belopp(f['aterkop'], valuta)}</b></div>"
         f"<div class='pi-row'><span>Andel av vinsten som går tillbaka till ägarna</span><b>{_pct(f['andel'], 0)}</b></div>"
         f"<div class='pi-row'><span>Förändring i antal aktier, hela perioden</span><b>{_pct(f['aktie_g'], 1, True)}</b></div>")
    kort(f"<div class='pi-h' style='font-size:24px'>Fas {f['fas']}: {f['namn']}</div>"
         f"<div class='pi-txt'>{f['text']}</div>" + steg(B.FASER, f["fas"], BLA))
    st.caption("Tumregler: förlust → fas 1–2; vinst och mer än hälften av vinsten tillbaka till ägarna (eller minskande antal "
               "aktier) → fas 4; krympande försäljning och vinst → fas 5; annars fas 3. Jämför Dickinson (2011) i fundamentalanalysen.")


def flik_vallgrav(vg, ticker):
    kol = st.columns(2)
    with kol[0]:
        kort("<div class='pi-kick'>Bredd (från nyckeltalen)</div>" + steg(B.BREDD, vg["bredd"]))
    with kol[1]:
        r = vg["riktning"]
        kort("<div class='pi-kick'>Riktning (rörelsemarginalens trend)</div>" +
             (steg(B.RIKTNING, r) if r else "<div class='pi-txt'>För lite historik.</div>"))
    tecken = "".join(f"<div class='pi-row'><span>✓ {_e(t)}</span></div>" for t in vg["tecken"]) or \
        "<div class='pi-txt'>Inga tydliga tecken på vallgrav i siffrorna.</div>"
    kort("<div class='pi-kick'>Vad siffrorna visar</div>" + tecken)
    if vg["op"]:
        _minidiagram(list(zip(vg["ar"], vg["op"])), BLA, 130, procent=True)
        st.caption("Rörelsemarginal per år.")

    st.markdown("##### Din bedömning av vallgravens källor")
    st.caption("Det här kan inte räknas fram ur siffror. Gör din egen bedömning – den vägs in i bredden och i omdömet.")
    egna = []
    for namn, fraga in B.KALLOR:
        egna.append(st.select_slider(f"**{namn}** – {fraga}", options=B.KALLA_NIVAER,
                                     value=st.session_state.get(f"vg_{ticker}_{namn}", "Ej bedömd"),
                                     key=f"vg_{ticker}_{namn}"))
    return egna


def flik_tillvaxt(t):
    kort("<div class='pi-kick'>Tillväxt</div>" + steg(B.TILLVAXT_NIVAER, t["betyg"]))
    k1, k2 = st.columns(2)
    lang = t["rev"]["max_ar"]
    with k1:
        kort(f"<div class='pi-kick' style='color:{GRON}'>Omsättning per år</div>"
             f"<div class='pi-row'><span>1 år</span><b>{_pct(t['rev'][1], 1, True)}</b></div>"
             f"<div class='pi-row'><span>3 år</span><b>{_pct(t['rev'][3], 1, True)}</b></div>"
             f"<div class='pi-row'><span>{lang} år</span><b>{_pct(t['rev']['lang'], 1, True)}</b></div>")
    with k2:
        kort(f"<div class='pi-kick' style='color:{BLA}'>Vinst per aktie per år</div>"
             f"<div class='pi-row'><span>1 år</span><b>{_pct(t['eps'][1], 1, True)}</b></div>"
             f"<div class='pi-row'><span>3 år</span><b>{_pct(t['eps'][3], 1, True)}</b></div>"
             f"<div class='pi-row'><span>5 år</span><b>{_pct(t['eps'][5], 1, True)}</b></div>")
    if t["arlig"]:
        df = pd.DataFrame(t["arlig"], columns=["år", "tillväxt"]).dropna()
        df["år"] = df["år"].astype(str)
        df["etikett"] = df["tillväxt"].map(lambda x: _pct(x, 1, True))
        df["färg"] = df["tillväxt"].map(lambda x: GRON if x >= 0 else ROD)
        bas = alt.Chart(df).encode(x=alt.X("år:N", title=None, axis=alt.Axis(labelAngle=0)),
                                   y=alt.Y("tillväxt:Q", title=None, axis=alt.Axis(format="%")))
        st.altair_chart((bas.mark_bar(cornerRadius=4).encode(color=alt.Color("färg:N", scale=None)) +
                         bas.mark_text(dy=-8, fontWeight="bold").encode(text="etikett:N")).properties(height=200),
                        width="stretch")
        st.caption("Omsättningens tillväxt år för år.")
    if not t["eps_serie"].empty:
        df = t["eps_serie"].rename("eps").reset_index()
        df.columns = ["datum", "eps"]
        st.altair_chart(alt.Chart(df).mark_line(color=BLA, strokeWidth=2.5).encode(
            x=alt.X("datum:T", title=None), y=alt.Y("eps:Q", title="Vinst per aktie, 12 mån")).properties(height=180),
            width="stretch")
    st.caption("Betyget bygger på omsättningens tillväxt per år över 3 år: under 0 % = 1, 0–5 % = 2, 5–10 % = 3, 10–15 % = 4, över 15 % = 5.")


def flik_ledning(le, bo):
    kort("<div class='pi-kick'>Ledning och kapitalallokering</div>" + steg(B.LEDNING_NIVAER, le["betyg"]))
    if bo["chef"]:
        kort(f"<div class='pi-kick'>{_e(bo['chef']['titel'])}</div><div class='pi-svar'>{_e(bo['chef']['namn'])}</div>"
             f"<div class='pi-row'><span>Insiders äger</span><b>{_pct(le['agande'], 2)}</b></div>")
    if le["kvartal"]:
        n = len(le["kvartal"])
        rubrik_farg = GRON if le["slog"] / n >= 0.5 else ROD
        df = pd.DataFrame(le["kvartal"])
        df["resultat"] = df["slog"].map({True: "Slog prognosen", False: "Missade prognosen"})
        bas = alt.Chart(df).encode(x=alt.X("etikett:N", sort=None, title=None, axis=alt.Axis(labelAngle=0)))
        ch = (bas.mark_tick(color=GRA, thickness=2, size=18).encode(y=alt.Y("prognos:Q", title="Vinst per aktie")) +
              bas.mark_circle(size=110).encode(
                  y="utfall:Q",
                  color=alt.Color("resultat:N", scale=alt.Scale(domain=["Slog prognosen", "Missade prognosen"], range=[GRON, ROD]),
                                  legend=alt.Legend(title=None, orient="bottom")),
                  tooltip=[alt.Tooltip("etikett:N", title="Kvartal"), alt.Tooltip("prognos:Q", title="Prognos", format=".2f"),
                           alt.Tooltip("utfall:Q", title="Utfall", format=".2f")]) +
              bas.mark_text(dy=-14, fontWeight="bold").encode(y="utfall:Q", text=alt.Text("utfall:Q", format=".2f")))
        st.markdown(f"**Vinst per aktie mot prognos** — <span style='color:{rubrik_farg};font-weight:700'>"
                    f"slog {le['slog']} av {n} · snitt {_pct(le['snitt'], 1, True)}</span>", unsafe_allow_html=True)
        st.altair_chart(ch.properties(height=220), width="stretch")
        st.caption("Grått streck = analytikernas prognos, prick = utfall.")
    kort(f"<div class='pi-kick'>Kapitalallokering</div>"
         f"<div class='pi-row'><span>Avkastning på investerat kapital (ROIC)</span><b>{_pct(le['roic'], 0)}</b></div>"
         f"<div class='pi-row'><span>Förändring i antal aktier senaste året</span><b>{_pct(le['aktier_g'], 1, True)}</b></div>")
    st.caption("Betyget: 1 poäng i grunden, plus slår prognoserna (minst 75 % av kvartalen = 1, minst 50 % = 0,5), "
               "ROIC ≥ 15 %, ej utspädning och insiders äger minst 1 %. Prognosdata för omsättning finns inte gratis.")


def flik_risk(rk):
    kort("<div class='pi-kick'>Risk</div>" + steg(B.RISK_NIVAER, rk["betyg"]))
    kol = st.columns(2)
    for i, (fraga, alt_, niva, txt) in enumerate(rk["fragor"]):
        with kol[i % 2]:
            kort(f"<div class='pi-svar' style='font-size:18px'>{_e(fraga)}</div>{tre_val(alt_, niva)}"
                 f"<div class='pi-txt'>{_e(txt)}</div>")
    st.caption("Risker utanför siffrorna – beroende av enskilda kunder, länder eller ny teknik – kräver årsredovisningen.")


def flik_vardering(a, g):
    if not a["val"] or not a["gr"]:
        with st.container(border=True):
            _matt_kort(a["tabell"], a["val"])
        st.warning("För lite historik för att räkna fram värderingszoner.")
        return
    with st.container(border=True):
        _matt_kort(a["tabell"], a["val"])
    with st.container(border=True):
        st.markdown(f"##### 2. Var ligger {a['val']['matt']} idag jämfört med de senaste 5 åren?")
        _diagram(a, a["val"])
        st.caption(f"Mittvärde {_sv(a['median'])}× (streckad grå linje), idag {_sv(a['nu_multipel'])}×. "
                   "Zonerna är percentil 10, 30, 70 och 90 av de senaste 5 åren. "
                   "Streckad blå linje: vart P/E går om kursen står still och prognoserna slår in.")
    with st.container(border=True):
        st.markdown("##### 3. Vad betyder det i pris per aktie?")
        _prisstege(a, g["valuta"] or "", g["pris"])


def flik_omdome(om, betyg, a, g, bd):
    if not om:
        st.warning("För lite data för ett omdöme.")
        return
    beslut = "".join(
        f"<div style='background:{BLA};color:#FFFFFF;transform:scale(1.04)'>{b}</div>" if i == om["beslut"]
        else f"<div>{b}</div>" for i, b in enumerate(B.BESLUT))
    kort(f"<div class='pi-beslut'>{beslut}</div>"
         f"<div class='pi-h' style='font-size:24px;border-left:4px solid {BLA};padding-left:12px'>{_e(om['rubrik'])}</div>")
    kort(f"<div class='pi-kick'>Fas</div><div class='pi-svar'>{betyg['_fas']}</div>")
    rader = []
    for namn, (b, niva) in betyg["visning"].items():
        rader.append(f"<div class='pi-row'><span>{namn}</span><span style='display:flex;gap:14px;align-items:center'>"
                     f"<b style='color:{_farg(b)}'>{_e(niva)}</b>{piller(b, _farg(b))}<b>{b if b else '–'}</b></span></div>")
    kort(f"<div style='display:flex;justify-content:space-between;align-items:baseline'>"
         f"<div class='pi-kick'>Bolaget</div><div>sammanvägt <b style='font-size:28px;color:{_farg(round(om['komposit']))}'>"
         f"{_sv(om['komposit'])}</b> / 5 · {om['niva']}</div></div>{''.join(rader)}")
    if om["vardbetyg"]:
        vb = om["vardbetyg"]
        txt = (f"{a['val']['matt']} {_sv(a['nu_multipel'])}× mot mittvärde {_sv(a['median'])}× senaste 5 åren. "
               f"Rimligt intervall {_sv(a['pris_gr'][1], 0)}–{_sv(a['pris_gr'][2], 0)} {g['valuta'] or ''}.")
        kort(f"<div class='pi-kick'>Värderingen</div><div class='pi-row' style='border:0'><span class='pi-txt'>{_e(txt)}</span>"
             f"<span style='display:flex;gap:14px;align-items:center'><b style='color:{_farg(vb)}'>{V.ZONER[a['zon']]}</b>"
             f"{piller(vb, _farg(vb))}<b>{vb}</b></span></div>")
        _prisstege(a, g["valuta"] or "", g["pris"])
    if bd.get("implicit_g") is not None:
        st.caption(f"Kontroll: kursen förutsätter ungefär {bd['implicit_g']:.0%} årlig tillväxt i fritt kassaflöde i 10 år "
                   "(omvänd kassaflödesvärdering).")
    st.caption("Omdömet: sammanvägt betyg för bolaget (lönsamhet, vallgrav, tillväxt, ledning, risk) kombinerat med "
               "värderingen. Bra bolag + attraktiv värdering = Köp, bra bolag + rimlig = Bevaka, bra bolag + dyr = Behåll, "
               "och så vidare. Tumregler, inte finansiell rådgivning.")


# ---------- Hela vyn ----------

def visa(d, g, r):
    st.markdown(CSS, unsafe_allow_html=True)
    valuta = g["valuta"] or ""
    a = V.analys(d, g, r["vardering"])

    # Inledning: kursen senaste 5 åren
    kurs = V._kurser(d)
    if not kurs.empty:
        utv = float(kurs.iloc[-1] / kurs.iloc[0] - 1)
        st.markdown(f"<div class='pi-h' style='text-align:center'>Är {_e(g['namn'])} billig eller dyr till "
                    f"{_sv(g['pris'], 2)} {_e(valuta)}?</div>", unsafe_allow_html=True)
        df = kurs.rename("kurs").reset_index()
        df.columns = ["datum", "kurs"]
        bas = alt.Chart(df).encode(x=alt.X("datum:T", title=None), y=alt.Y("kurs:Q", title=None, scale=alt.Scale(zero=False)))
        st.altair_chart((bas.mark_area(color=GRON, opacity=0.10) + bas.mark_line(color=GRON, strokeWidth=2))
                        .properties(height=200), width="stretch")
        st.markdown(f"<div style='text-align:center;font-size:16px'><b style='color:{GRON if utv >= 0 else ROD}'>"
                    f"{_pct(utv, 0, True)}</b> senaste 5 åren</div>", unsafe_allow_html=True)

    bo = B.bolaget(d, g, r)
    f = B.fas5(d, g, r)
    vg = B.vallgrav(d, g, r)
    t = B.tillvaxt5(d, g, r)
    le = B.ledning(d, g, r)
    rk = B.risk5(d, g, r)

    flikar = st.tabs(["Bolaget", "Fas", "Vallgrav", "Tillväxt", "Ledning", "Risk", "Värdering", "Omdöme"])
    with flikar[0]:
        flik_bolaget(bo, g)
    with flikar[1]:
        flik_fas(f, g)
    with flikar[2]:
        egna = flik_vallgrav(vg, d["ticker"])
    with flikar[3]:
        flik_tillvaxt(t)
    with flikar[4]:
        flik_ledning(le, bo)
    with flikar[5]:
        flik_risk(rk)
    with flikar[6]:
        flik_vardering(a, g)

    bredd, egen = B.vallgrav_med_egen(vg, egna)
    lb = B.lonsamhet_betyg(r)
    betyg = {"lonsamhet": lb, "vallgrav": bredd, "tillvaxt": t["betyg"], "ledning": le["betyg"], "risk": rk["betyg"]}
    om = B.omdome(betyg, a.get("zon"))
    visning = {
        "Lönsamhet": (lb, B.SAMMANFATTNING.get(lb, "–")),
        "Vallgrav, bredd" + (" (inkl. din bedömning)" if egen else ""): (bredd, B.BREDD[bredd - 1]),
        "Vallgrav, riktning": (vg["riktning"], B.RIKTNING[vg["riktning"] - 1] if vg["riktning"] else "–"),
        "Tillväxt": (t["betyg"], B.TILLVAXT_NIVAER[t["betyg"] - 1] if t["betyg"] else "–"),
        "Ledning": (le["betyg"], B.LEDNING_NIVAER[le["betyg"] - 1]),
        "Risk (5 = lägst risk)": (rk["betyg"], B.RISK_NIVAER[rk["betyg"] - 1]),
    }
    with flikar[7]:
        flik_omdome(om, {"visning": visning, "_fas": f"{f['fas']} av 5 · {f['namn']}"}, a, g, r["billig_dyr"])
