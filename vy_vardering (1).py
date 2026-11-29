"""Gränssnittet för vyn "Billig eller dyr?"."""
import html

import altair as alt
import pandas as pd
import streamlit as st

import vardering as V

ZONFARG = ["#D7EEDF", "#E9F5EC", "#F6EFD9", "#FBE6E1", "#F6D3CC"]
ZONTEXT = ["#0F5F4A", "#0F5F4A", "#7A5A08", "#9A3412", "#9A3412"]
OMDOME = {0: "Billig", 1: "Billig", 2: "Rimlig", 3: "Dyr", 4: "Dyr"}


def _sv(x, dec=1):
    return "–" if x is None else f"{x:,.{dec}f}".replace(",", " ").replace(".", ",").replace("-", "−")


def _matt_kort(rader, val_m):
    st.markdown("##### 1. Vilket mått passar bäst?")
    huvud = st.columns([1.2, 1, 1])
    huvud[1].caption("SENASTE 12 MÅN")
    huvud[2].caption("FRAMÅT (I ÅR)")
    for r in rader:
        c = st.columns([1.2, 1, 1])
        c[0].markdown(f"**{r['matt']}**")
        for kol, varde, ok, typ in [(c[1], r["bakåt"], r["ok_b"], "bakåt"), (c[2], r["framåt"], r["ok_f"], "framåt")]:
            if varde is None:
                kol.markdown("<span style='color:#6B7280'>saknas</span>", unsafe_allow_html=True)
                continue
            bast = val_m and r["matt"] == val_m["matt"] and typ == val_m["typ"]
            ikon = "✓" if ok else "✗"
            farg = "#0F766E" if ok else "#B91C1C"
            stil = ("border:2px solid #0F766E;background:#E9F5EC;" if bast else "border:1px solid #E2E5EB;background:#FFFFFF;")
            etikett = " <span style='font-size:11px;font-weight:700;color:#0F766E'>BÄST LÄMPAT</span>" if bast else ""
            kol.markdown(f"<div style='{stil}border-radius:10px;padding:8px 12px;display:flex;justify-content:space-between'>"
                         f"<b>{_sv(varde)}×</b>{etikett}<span style='color:{farg};font-weight:700'>{ikon}</span></div>",
                         unsafe_allow_html=True)
    if val_m:
        st.caption(val_m["motiv"] + " Mått över 100× eller negativa är markerade med ✗ eftersom de inte säger något användbart.")


def _diagram(a, val_m):
    hist, gr = a["hist"], a["gr"]
    df = hist.rename("multipel").reset_index()
    df.columns = ["datum", "multipel"]
    slut = max([df["datum"].max()] + [f["datum"] for f in a["fram"]]) + pd.Timedelta(days=30)
    start = df["datum"].min()
    lo = min(df["multipel"].min(), *(f["multipel"] for f in a["fram"]), gr[0]) * 0.9
    hi = max(df["multipel"].max(), *(f["multipel"] for f in a["fram"]), gr[-1]) * 1.08
    kanter = [lo] + gr + [hi]
    band = pd.DataFrame([{"start": start, "slut": slut, "y0": kanter[i], "y1": kanter[i + 1], "zon": V.ZONER[i]}
                         for i in range(5)])
    skala = alt.Scale(domain=V.ZONER, range=ZONFARG)
    y = alt.Y("multipel:Q", title=f"{val_m['matt']} (×)", scale=alt.Scale(domain=[lo, hi], nice=False))
    lager = [
        alt.Chart(band).mark_rect(opacity=0.9).encode(
            x="start:T", x2="slut:T", y=alt.Y("y0:Q", scale=alt.Scale(domain=[lo, hi], nice=False)), y2="y1:Q",
            color=alt.Color("zon:N", scale=skala, legend=alt.Legend(title=None, orient="bottom"))),
        alt.Chart(pd.DataFrame({"y": [a["median"]]})).mark_rule(strokeDash=[4, 4], color="#8A93A3").encode(y="y:Q"),
        alt.Chart(df).mark_line(color="#0E1726", strokeWidth=2).encode(
            x=alt.X("datum:T", title=None), y=y,
            tooltip=[alt.Tooltip("datum:T", title="Datum"), alt.Tooltip("multipel:Q", title=val_m["matt"], format=".1f")]),
        alt.Chart(pd.DataFrame({"x": [df["datum"].max()]})).mark_rule(color="#5B6577").encode(x="x:T"),
    ]
    if a["fram"]:
        fdf = pd.DataFrame([{"datum": df["datum"].max(), "multipel": a["nu_multipel"], "namn": "idag"}] +
                           [{"datum": f["datum"], "multipel": f["multipel"], "namn": f["namn"]} for f in a["fram"]])
        lager += [
            alt.Chart(fdf).mark_line(strokeDash=[6, 4], color="#1F4FE0", strokeWidth=2).encode(x="datum:T", y="multipel:Q"),
            alt.Chart(fdf).mark_point(filled=True, size=70, color="#1F4FE0").encode(
                x="datum:T", y="multipel:Q",
                tooltip=[alt.Tooltip("namn:N", title="Vinst"), alt.Tooltip("multipel:Q", title=val_m["matt"], format=".1f")]),
            alt.Chart(fdf.iloc[1:]).mark_text(dy=-12, fontWeight="bold", color="#1F4FE0").encode(
                x="datum:T", y="multipel:Q", text=alt.Text("multipel:Q", format=".1f")),
        ]
    st.altair_chart(alt.layer(*lager).properties(height=320), width="stretch")


def _prisstege(a, valuta, pris):
    pg = a["pris_gr"]
    steg = (pg[-1] - pg[0]) / 3
    lo, hi = pg[0] - steg, pg[-1] + steg
    kanter = [lo] + pg + [hi]
    i = a["zon"]
    andel = 0.0 if pris <= lo else 1.0 if pris >= hi else (pris - kanter[i]) / (kanter[i + 1] - kanter[i])
    pos = (i + min(max(andel, 0.02), 0.98)) * 20  # varje zon är 20 % bred
    seg = "".join(
        f"<div style='flex:1;background:{'#0E1726' if j == i else ZONFARG[j]};color:{'#FFFFFF' if j == i else ZONTEXT[j]};"
        f"padding:12px 4px;text-align:center;font-size:13px;font-weight:600'>{V.ZONER[j]}</div>" for j in range(5))
    etiketter = "".join(
        f"<div style='position:absolute;left:{(k + 1) * 20}%;transform:translateX(-50%);font-weight:700'>"
        f"{_sv(pg[k], 0)}</div>" for k in range(4))
    st.markdown(
        f"<div style='position:relative;margin:34px 0 8px'>"
        f"<div style='position:absolute;left:{pos}%;top:-30px;transform:translateX(-50%);font-weight:700;white-space:nowrap'>"
        f"Nu {_sv(pris, 2)} {html.escape(valuta)} ▼</div>"
        f"<div style='display:flex;gap:3px;border-radius:12px;overflow:hidden'>{seg}</div>"
        f"<div style='position:relative;height:24px;margin-top:6px;font-size:14px'>{etiketter}</div></div>",
        unsafe_allow_html=True)


def visa(d, g, val, bd):
    a = V.analys(d, g, val)
    val_m = a["val"]
    valuta = g["valuta"] or ""
    with st.container(border=True):
        _matt_kort(a["tabell"], val_m)

    if not val_m or not a["gr"]:
        st.warning("Det finns för lite historik för att räkna fram värderingszoner för den här aktien.")
        return

    i = a["zon"]
    omd = OMDOME[i]
    with st.container(border=True):
        st.markdown(f"##### 2. Var ligger {val_m['matt']} idag jämfört med de senaste 5 åren?")
        _diagram(a, val_m)
        bas_txt = "årets förväntade vinst" if val_m["typ"] == "framåt" else (
            "de senaste 12 månadernas vinst" if val_m["matt"] == "P/E" else "försäljningen per aktie")
        fram_txt = ""
        if a["fram"]:
            fram_txt = " Den streckade blå linjen visar vart P/E går om kursen står still och analytikernas prognoser slår in: " + \
                       ", ".join(f"{_sv(f['multipel'])}× på vinsten {f['namn']}" for f in a["fram"]) + "."
        st.caption(f"Zonerna bygger på hur {val_m['matt']} har varierat de senaste 5 åren (percentil 10, 30, 70 och 90). "
                   f"Mittvärde {_sv(a['median'])}× (streckad grå linje). Idag {_sv(a['nu_multipel'])}× på {bas_txt}." + fram_txt)

    with st.container(border=True):
        st.markdown(f"##### 3. Vad betyder det i pris per aktie?")
        _prisstege(a, valuta, g["pris"])
        pg = a["pris_gr"]
        st.caption(f"Priserna är zongränserna gånger {bas_txt} ({_sv(val_m['bas'], 2)} {valuta} per aktie).")

    farg = {"Billig": "#0F766E", "Rimlig": "#A16207", "Dyr": "#C2410C"}[omd]
    with st.container(border=True):
        st.markdown(f"<div style='font-size:13px;font-weight:600;color:#5B6577;letter-spacing:.05em'>OMDÖME</div>"
                    f"<div style='font-size:34px;font-weight:800;color:{farg}'>{omd}</div>", unsafe_allow_html=True)
        st.write(f"Till kursen {_sv(g['pris'], 2)} {valuta} ligger aktien i zonen **{V.ZONER[i].lower()}**. "
                 f"Rimligt intervall utifrån historiken: **{_sv(pg[1], 0)}–{_sv(pg[2], 0)} {valuta}** per aktie.")
        if bd.get("implicit_g") is not None:
            st.write(f"Kontroll med omvänd kassaflödesvärdering: kursen förutsätter ungefär "
                     f"**{bd['implicit_g']:.0%}** årlig tillväxt i fritt kassaflöde de kommande 10 åren.")
        st.caption("Bedömningen jämför aktien med sig själv. Ett bolag kan ha varit dyrt hela perioden – jämför därför "
                   "också med jämförelsebolag och kassaflödesvärderingen i fundamentalanalysen. "
                   "Forskning: Campbell & Shiller (1998) om värderingstal och framtida avkastning; Fama & French (1992).")
