"""Listor från NeuroQuant Signalcenter: filtrera, sök, se var ett instrument finns, globala index, exporter och kontroller."""
import html
import io

import pandas as pd
import streamlit as st

import signalcenter as SC

NYCKLAR = ["li_kat", "li_reg", "li_sek", "li_bors", "li_exkl", "li_sok", "li_aktier", "li_bev"]
CSS = """<style>
.li-tag{display:inline-block;border-radius:999px;padding:2px 10px;font-size:12px;font-weight:700;margin-right:6px}
.li-exp{background:#E7F6EF;color:#0F766E}.li-tol{background:#FFF4E0;color:#A16207}.li-ext{background:#EEF2FF;color:#3730A3}
</style>"""
ETIKETT_KLASS = {SC.FRAN_EXPORT: "li-exp", SC.TOLKAD: "li-tol", SC.EXTERN: "li-ext"}


def _tag(t):
    return f"<span class='li-tag {ETIKETT_KLASS.get(t, 'li-tol')}'>{html.escape(t)}</span>"


def _rensa():
    for k in NYCKLAR:
        st.session_state.pop(k, None)


def _screena(urval):
    st.session_state["sc_urval"] = urval
    st.session_state["sc_marknad_senast"] = "📋 Mitt urval"
    st.session_state["sc_marknad"] = "📋 Mitt urval"
    st.session_state["sc_lage"] = "🌍 Screena marknad"


def _rad_val(df, key, hojd=480, konf=None):
    try:
        ev = st.dataframe(df, hide_index=True, width="stretch", height=hojd, on_select="rerun", selection_mode="single-row",
                          key=key, column_config=konf or {})
        rader = ev.selection.rows if ev is not None and hasattr(ev, "selection") else []
        return int(rader[0]) if isinstance(rader, (list, tuple)) and rader else None
    except TypeError:
        st.dataframe(df, hide_index=True, width="stretch", height=hojd)
        return None


def _csv(df):
    b = io.StringIO()
    df.to_csv(b, index=False, sep=";")
    return ("\ufeff" + b.getvalue()).encode("utf-8")


def visa():
    st.markdown(CSS, unsafe_allow_html=True)
    st.markdown("<div style='font-size:34px;font-weight:800;color:#0E1726'>Listor från Signalcenter</div>"
                "<div style='color:#5B6577;margin-bottom:6px'>Välj en lista och se alla instrument i den – eller sök på ett bolag och se "
                "alla listor där det finns.</div>", unsafe_allow_html=True)
    r = SC.register()
    if r is None:
        st.error("Datafilen signalcenter_data.json saknas i appens mapp på GitHub. Ladda upp den så visas listorna här.")
        return
    st.caption(f"Export {r.datum} · {len(r.exporter)} filer · {len(r.tab)} unika poster · fil: {r.fil.rsplit('/', 1)[-1]}. "
               f"{_tag(SC.FRAN_EXPORT)}{_tag(SC.TOLKAD)}{_tag(SC.EXTERN)}", unsafe_allow_html=True)
    t1, t2, t3, t4, t5, t6 = st.tabs(["🔎 Filter och sök", "🌐 Globala index", "📁 Exporter", "🖼 Bildserie",
                                      "🔗 Saknade kopplingar", "✅ Kontroller"])
    with t1:
        _filter(r)
    with t2:
        _globala(r)
    with t3:
        _exporter(r)
    with t4:
        _bildserie(r)
    with t5:
        _saknade(r)
    with t6:
        _kontroller(r)


# ---------- Filter och sök ----------

def _filter(r):
    import vy_screening as VS
    t = r.tab
    c = st.columns([3, 1.3, 1])
    sok = c[0].text_input("Sök", key="li_sok", placeholder="Bolag, symbol eller ISIN – t.ex. Sectra, RATO-B.ST, Spanien")
    endast = c[1].toggle("Endast aktier", key="li_aktier", help="Håller ETF, ETP, index, terminer, krypto, råvaror och valutapar utanför.")
    c[2].button("Rensa allt", on_click=_rensa, width="stretch")

    def antal(fn):
        return lambda v: f"{v} ({fn(v)})"
    kat_n = t["typ_förslag"].value_counts()
    reg_n = t["region"].value_counts()
    sek_n = pd.Series([x for v in t["sektorval"] for x in v]).value_counts()
    alt_kat = r.menyer["Kategori"] + [k for k in kat_n.index if k not in r.menyer["Kategori"]] + [SC.OKANT]
    f = st.columns(4)
    kat = f[0].multiselect("1. Kategori", alt_kat, key="li_kat",
                           format_func=lambda v: f"{v} ({int(t['typ_förslag'].isna().sum()) if v == SC.OKANT else int(kat_n.get(v, 0))})")
    reg = f[1].multiselect("2. Region", r.menyer["Region"] + [SC.OKANT], key="li_reg",
                           format_func=lambda v: f"{v}{' (Spanien)' if v == 'Spain' else ''} "
                                                 f"({int(t['region'].isna().sum()) if v == SC.OKANT else int(reg_n.get(v, 0))})")
    sek = f[2].multiselect("3. Sektor", r.sektor_alternativ() + [SC.OKANT], key="li_sek",
                           format_func=lambda v: f"{v} ({int((t['sektorval'].map(len) == 0).sum()) if v == SC.OKANT else int(sek_n.get(v, 0))})")
    bors = f[3].multiselect("4. Börslista", r.borslista_alternativ() + [SC.OKANT], key="li_bors",
                            format_func=lambda v: f"{v} ({int((t['borslistor'].map(len) == 0).sum()) if v == SC.OKANT else r.borslistor[v.split(' / ', 1)[1]]['antal']})")
    g = st.columns([2, 2])
    exkl = g[0].multiselect("Exkludera (börslista)", r.borslista_alternativ(), key="li_exkl",
                            help="Tas bort sist, efter alla andra filter.")
    listor = VS._las_listor()
    bev = g[1].selectbox("Bevakningslista", ["Alla"] + list(listor), key="li_bev")
    st.caption("Flera val i samma filter = något av dem (union). Olika filter = alla måste stämma (OCH). Exkludera tillämpas sist. "
               "Region bygger på symbolens suffix – ”Utan suffix” ger inget säkert land och visas som Okänt. Typ, marknad, sektor och "
               "bransch är tolkningar, medlemskap i filer och börslistor kommer från exporten.")
    ids = r.filtrera(kat, reg, sek, bors, exkl, endast, sok, symboler=listor.get(bev) if bev != "Alla" else None)
    tab = r.tabell(ids)
    k = st.columns(4)
    VS._kpi(k[0], "Träffar", f"{len(ids):,}".replace(",", " "), "unika poster" + ("" if any([kat, reg, sek, bors, exkl, sok, endast, bev != "Alla"]) else " · inga filter"))
    VS._kpi(k[1], "Aktier", int(t.loc[ids, "ar_aktie"].sum()) if ids else 0, "enligt arbetsklassificeringen")
    VS._kpi(k[2], "Med symbol", int(t.loc[ids, "symbol"].notna().sum()) if ids else 0, "övriga saknar symbol i exporten")
    VS._kpi(k[3], "Med ISIN", int(t.loc[ids, "isin"].notna().sum()) if ids else 0, "giltig kontrollsiffra")
    if not ids:
        st.info("0 träffar för de valda filtren.")
        return
    vis = tab.drop(columns=["id"])
    val = _rad_val(vis, "li_tabell", 520)
    e = st.columns([1, 1, 2])
    e[0].download_button("⬇️ Exportera hela urvalet (CSV)", _csv(vis), f"signalcenter_urval_{len(ids)}.csv", "text/csv", width="stretch")
    symb = [s for s in tab["Symbol"] if s]
    with e[1].popover(f"📋 Kopiera {len(symb)} symboler", width="stretch"):
        st.code(", ".join(symb), language=None)
    aktier = [y for y, a in zip(t.loc[ids, "yahoo"], t.loc[ids, "ar_aktie"]) if y and a]
    if aktier:
        urval = {y: n for y, n, a in zip(t.loc[ids, "yahoo"], t.loc[ids, "namn"], t.loc[ids, "ar_aktie"]) if y and a}
        urval = dict(list(urval.items())[:600])
        e[2].button(f"▶ Screena aktierna i urvalet ({len(urval)} st)", width="stretch", on_click=_screena, args=(urval,),
                    help="Öppnar urvalet i Screening med teknisk analys, fundamenta och strategier. Högst 600 åt gången.")
    i = int(tab["id"].iloc[val]) if val is not None else (int(tab["id"].iloc[0]) if len(tab) == 1 else None)
    if i is None:
        st.caption("Klicka på en rad för att se alla listor där instrumentet finns.")
        return
    _detalj(r, i, listor)


def _detalj(r, i, listor):
    import vy_screening as VS
    rad = r.tab.loc[i]
    st.divider()
    st.markdown(f"### {html.escape(rad['namn'])}")
    st.markdown(f"**Symbol:** `{rad['symbol'] or '–'}` · **ISIN:** `{rad['isin'] or '–'}` · **id:** {i}"
                + (f" · Yahoo-notation: `{rad['yahoo']}`" if rad["yahoo"] and rad["yahoo"] != rad["symbol"] else ""))
    k = st.columns(4)
    for kol, (rub, v) in zip(k, [("Typ", rad["typ_förslag"]), ("Marknad", rad["noteringsmarknad_förslag"]),
                                 ("Sektor", rad["sektor_förslag"]), ("Bransch", rad["bransch_förslag"])]):
        kol.markdown(f"<div style='font-size:12px;color:#5B6577;font-weight:700'>{rub.upper()} {_tag(SC.TOLKAD)}</div>"
                     f"<div style='font-size:18px;font-weight:700'>{html.escape(str(v or 'Uppgift saknas'))}</div>", unsafe_allow_html=True)
    st.caption(f"Sektorkälla: {rad['sektorkälla'] or '–'}" + (f" ({r.d['källor'].get(rad['sektorkälla'])})" if isinstance(r.d['källor'].get(rad['sektorkälla']), str) else "")
               + f" · Extern klass: {rad['extern_klass'] or '–'}")
    vf = r.var_finns(i)
    st.markdown(f"**Finns i {len(vf)} filer, listor och index**")
    if len(vf):
        st.dataframe(vf, hide_index=True, width="stretch")
    if rad["ar_aktie"] and rad["yahoo"]:
        c = st.columns(3)
        c[0].button("📄 Aktieanalys", key=f"li_oppna_{i}", on_click=VS._oppna, args=(rad["yahoo"], "oversikt"))
        c[1].button("🎯 Strategier", key=f"li_str_{i}", on_click=VS._oppna, args=(rad["yahoo"], "strategier"))
        with c[2]:
            VS._bevaka_knapp(rad["yahoo"], listor, f"li{i}")


# ---------- Globala index ----------

def _globala(r):
    rader = []
    for n, g in enumerate(r.globala, 1):
        tr = g.get("träffar")
        rader.append({"Nr": n, "Namn": g["namn"], "Symbol": g["symbol"], "Typ": g["typ"], "Källa": g["källa"],
                      "Aktier": "Underlag saknas" if tr is None else str(len(tr)), "Metod": g["metod"]})
    df = pd.DataFrame(rader)
    st.caption("Alla 47 rader i filordning, även de utan symbol. ”Underlag saknas” = ingen koppling till aktier är gjord (inte 0). "
               "S&P 500 är både ett indexinstrument (^GSPC) och en börslista med aktier – de hålls åtskilda. En ETF:s innehav kräver "
               "eget innehavsunderlag. OSEBX och OSEAX är olika index. OMXSC25 är originalnamnet i filen för ^OMXC25.")
    val = _rad_val(df, "li_glob", 560)
    if val is None:
        st.caption("Klicka på ett index för att se instrumentet och eventuella matchade aktier.")
        return
    g = r.globala[val]
    st.markdown(f"### {html.escape(g['namn'])}")
    st.markdown(f"**Instrumentet:** symbol `{g['symbol'] or 'saknas'}` · typ {g['typ']} · id {g['id']}")
    tr = g.get("träffar")
    et = SC.FRAN_EXPORT if g["källa"] == "Fil 5" else (SC.TOLKAD if str(g["källa"]).startswith("Fil") or g["källa"] == "SP500" else SC.EXTERN)
    if tr is None:
        st.info("Underlag saknas – ingen koppling till aktier. Ingen slutsats om antal underliggande aktier.")
        return
    kalla = r.d["källor"].get(g["källa"])
    st.markdown(f"**Matchade aktier: {len(tr)}** {_tag(et)} · källa {html.escape(str(g['källa']))}"
                + (f" ({html.escape(kalla)})" if isinstance(kalla, str) else "") + f" · metod: {html.escape(g['metod'])}",
                unsafe_allow_html=True)
    st.caption("En träff är en jämförelse med ett publikt underlag – ingen garanti för officiellt medlemskap på exportdagen.")
    st.dataframe(r.tabell(tr).drop(columns=["id"]), hide_index=True, width="stretch", height=380)


# ---------- Exporter ----------

def _exporter(r):
    namn = [f"Fil {e['nr']}: {e['rubrik']} ({e['antal']} rader)" for e in r.exporter]
    v = st.selectbox("Export", namn, key="li_exp")
    e = r.exporter[namn.index(v)]
    st.markdown(f"**{html.escape(e['fil'])}** · {e['antal']} rader · {e['aktier']} troliga aktier")
    if e["nr"] in (2, 3, 4):
        st.caption("Urvalets exakta filter är inte fastställt – behålls som eget urval med sitt filnummer.")
    if e["nr"] == 10:
        L = r.borslistor
        st.caption(f"Fil 10 delas i S&P 500 ({L['S&P 500']['antal']}), .HE ({L['OMXHPI']['antal']}), .CO ({L['OMXCPI']['antal']}), "
                   f".OL ({L['OSEAX']['antal']}) och .ST (242, varav {len(r.fil10_utan)} utan identifierad delmarknad).")
    ids = e["id_i_filordning"]
    tab = r.tabell(ids).drop(columns=["id"])
    tab.insert(0, "Excelrad", range(2, len(ids) + 2))
    tab.insert(0, "Position", range(1, len(ids) + 1))
    st.dataframe(tab, hide_index=True, width="stretch", height=520)
    st.download_button("⬇️ Exportera listan (CSV)", _csv(tab), f"signalcenter_fil{e['nr']}.csv", "text/csv")


# ---------- Bildserie ----------

def _bildserie(r):
    gid = {g["id"] for g in r.globala}
    df = pd.DataFrame([{"Nr": b["nr"], "id": b["id"], "Namn": b["namn"], "Symbol": b["symbol"], "Typ": b["typ"],
                        "I Globala index": "Ja" if b["id"] in gid else ""} for b in r.bildserie])
    st.caption(f"{len(df)} instrument matchade från de överlappande skärmbilderna. Alla finns redan i registret; "
               f"{(df['I Globala index'] == 'Ja').sum()} finns även i exporten Globala index.")
    st.dataframe(df, hide_index=True, width="stretch", height=560)


# ---------- Saknade kopplingar ----------

def _saknade(r):
    st.caption("Alla ursprungsrader behålls. Här listas det som saknar symbol, ISIN eller koppling. Saknade värden fylls aldrig i med gissningar.")
    for namn, df in r.saknade().items():
        with st.expander(f"{namn} ({len(df)})", expanded=namn == "Refererade id som saknas"):
            if len(df):
                st.dataframe(df, hide_index=True, width="stretch", height=min(36 * len(df) + 40, 400))
            else:
                st.caption("Inga.")


# ---------- Kontroller ----------

def _kontroller(r):
    k = r.kontroller()
    ok = int(k["OK"].sum())
    (st.success if ok == len(k) else st.error)(f"{ok} av {len(k)} kontroller klarade.")
    k = k.assign(Status=k["OK"].map({True: "✅", False: "❌"}))[["Status", "Kontroll", "Värde", "Förväntat"]]
    k["Värde"] = k["Värde"].astype(str)
    k["Förväntat"] = k["Förväntat"].astype(str)
    st.dataframe(k, hide_index=True, width="stretch", height=min(36 * len(k) + 40, 900))
    st.caption("Kontrollerna körs mot datafilen varje gång appen startar. Filtren i fliken Filter och sök påverkas inte.")
