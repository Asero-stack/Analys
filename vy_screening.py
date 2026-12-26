"""Vyn Screening: välj marknad (med trend), screena tekniskt på hela marknaden och fundamentalt på de bästa."""
import html
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
import streamlit as st

import betyg as BT
import data
import marknader as M
import nyckeltal as N
import screening as S
import signaler as SG
import sokruta
import tv
import vy_strategier
import signalcenter as SC

STANDARDKOLUMNER = ["pe", "ps", "rev_g", "eps_g", "ebit_m", "roe", "roic", "ev_ebit", "nd_ebitda", "direkt"]
GRON, ROD, GUL, GRA = "#0F766E", "#B42318", "#A16207", "#9AA3B2"
MAX_FUND = 60
AKTIE = "📄 Aktieanalys"
FLIKNAMN = {"teknisk": "Teknisk analys", "fairvalue": "Fair value", "oversikt": "Översikt", "strategier": "Strategier"}


def _oppna(ticker, flik="oversikt"):
    """Öppnar aktieanalysen för en aktie i samma vy (körs som callback innan sidan ritas om)."""
    st.session_state["vald_ticker"] = ticker
    st.session_state["sc_lage"] = AKTIE
    st.session_state["aktie_vy"] = FLIKNAMN.get(flik, "Översikt")
    st.session_state["fran_screening"] = True


def _sokfilter(rader, key):
    """Sökruta för att hitta aktier i resultatet (namn, ticker eller sektor)."""
    q = st.text_input("Sök i resultatet", key=key, placeholder="🔎 Sök på namn, ticker eller sektor …",
                      label_visibility="collapsed").strip().lower()
    if not q:
        return rader
    return [r for r in rader if q in (str(r.get("namn", "")) + " " + r["ticker"] + " " + str(r.get("sektor", ""))).lower()]
CSS = """<style>
.pi-kpi{border:1px solid #E2E5EB;border-radius:14px;padding:12px 14px;background:#FFFFFF;height:100%}
.pi-kpi .t{font-size:11px;font-weight:700;letter-spacing:.06em;color:#5B6577;text-transform:uppercase}
.pi-kpi .v{font-size:24px;font-weight:800;color:#0E1726;line-height:1.25}
.pi-kpi .s{font-size:12px;color:#5B6577}
.pi-mk{border:1px solid #E2E5EB;border-radius:12px;padding:10px 12px;background:#FFFFFF;margin-bottom:8px}
.pi-mk.vald{border:2px solid #1F4FE0;box-shadow:0 4px 14px rgba(31,79,224,.15)}
.pi-mk .n{font-weight:700;font-size:14px;color:#0E1726}
.pi-mk .b{display:inline-block;font-size:11px;font-weight:800;padding:2px 8px;border-radius:999px;color:#FFFFFF;margin-top:4px}
.pi-mk .x{font-size:12px;color:#5B6577;margin-top:3px}
.pi-banner{border-radius:16px;padding:18px 22px;background:#FFFFFF;border:1px solid #E2E5EB;border-left:8px solid var(--f);margin:6px 0 12px}
.pi-sig{display:flex;gap:10px;align-items:flex-start;padding:8px 10px;border-radius:10px;border-left:4px solid var(--f);background:#FAFBFC;margin-bottom:6px}
.pi-sig .n{font-weight:700;font-size:14px;color:#0E1726}
.pi-sig .x{font-size:13px;color:#4A5568}
.pi-grupp{font-size:12px;font-weight:700;letter-spacing:.06em;color:#5B6577;text-transform:uppercase;margin:10px 0 4px}
</style>"""
TOLKNING = {
    "Upptrend": "Marknaden är i upptrend – de flesta aktier får medvind. Följ trenden och köp svackor i starka aktier.",
    "Nedtrend": "Marknaden är i nedtrend – de flesta aktier faller med index. Var selektiv, minska positionsstorleken eller vänta.",
    "Sidled": "Marknaden saknar tydlig riktning. Var selektiv och kräv fler gröna signaler innan köp.",
}


def _pct(x, dec=0, sign=True):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "–"
    s = f"{x * 100:.{dec}f} %".replace(".", ",").replace("-", "−")
    return "+" + s if sign and x > 0 else s


def _stj(x):
    return "–" if x is None else f"{BT.stjarnor(x)} {x:.1f}".replace(".", ",")


# ---------- Data (cachad) ----------

@st.cache_data(ttl=3600, show_spinner=False)
def _index(kod):
    h = data.kurs_historik(kod)
    return h["Close"] if not h.empty else pd.Series(dtype=float)


@st.cache_data(ttl=3600, show_spinner=False)
def _marknadsindex(marknad):
    for kod in M.MARKNADER[marknad]["index"]:
        s = _index(kod)
        if s is not None and len(s) > 260:
            return kod, s
    return None, pd.Series(dtype=float)


@st.cache_data(ttl=3 * 3600, show_spinner=False)
def _kurser(tickers: tuple):
    return data.kurser_batch(tickers)


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def _fund(ticker):
    try:
        d = data.hamta(ticker)
        etf = SG.SEKTOR_ETF.get((d.get("info") or {}).get("sector", ""))
        return S.rad(d, _index(BT.indexkod(ticker)), _index(etf) if etf else None, _index("^GSPC"))
    except Exception:
        return {"ticker": ticker, "ok": False}


# ---------- Bevakningslistor ----------

def _las_listor():
    if "bev" not in st.session_state:
        txt = st.query_params.get("bl", "")
        listor = {}
        for del_ in txt.split("|"):
            if "~" in del_:
                n, t = del_.split("~", 1)
                listor[n] = [x for x in t.split(",") if x]
        st.session_state["bev"] = listor
    return st.session_state["bev"]


def _spara_listor(listor):
    st.session_state["bev"] = listor
    if listor:
        st.query_params["bl"] = "|".join(f"{n}~{','.join(t)}" for n, t in listor.items())
    else:
        st.query_params.pop("bl", None)


# ---------- Hjälpdelar ----------

def _segment(label, alternativ, key, default=None):
    try:
        v = st.segmented_control(label, alternativ, default=default or alternativ[0], key=key, label_visibility="collapsed")
        return v or (default or alternativ[0])
    except Exception:
        return st.radio(label, alternativ, horizontal=True, key=key + "_r", label_visibility="collapsed")


def _kpi(kol, titel, varde, under=""):
    kol.markdown(f"<div class='pi-kpi'><div class='t'>{html.escape(titel)}</div><div class='v'>{html.escape(str(varde))}</div>"
                 f"<div class='s'>{html.escape(under)}</div></div>", unsafe_allow_html=True)


def _namn(r):
    return f"{sokruta.flagga(r['ticker'])} {r.get('namn') or r['ticker']} ({r['ticker']})"


def _pills(label, alternativ, key, help_=None):
    try:
        return st.pills(label, alternativ, selection_mode="multi", key=key, help=help_) or []
    except Exception:
        return st.multiselect(label, alternativ, key=key + "_m", help=help_)


def _signalpanel(sig, nycklar):
    for g in SG.GRUPPER:
        k_i_g = [k for k in nycklar if SG.SIGNALER[k][1] == g]
        if not k_i_g:
            continue
        st.markdown(f"<div class='pi-grupp'>{html.escape(g)}</div>", unsafe_allow_html=True)
        for k in k_i_g:
            nm, _, forkl, forsk = SG.SIGNALER[k]
            s = sig.get(k, {"status": None, "text": "Data saknas"})
            farg = {1: GRON, -1: ROD}.get(s["status"], GRA)
            st.markdown(f"<div class='pi-sig' style='--f:{farg}' title='{html.escape(forkl + ' Forskning: ' + forsk)}'>"
                        f"<div>{SG.PRICKAR[s['status']]}</div><div><div class='n'>{html.escape(nm)}</div>"
                        f"<div class='x'>{html.escape(s['text'])}</div></div></div>", unsafe_allow_html=True)


def _valj_rad(df, konf, key):
    try:
        ev = st.dataframe(df, hide_index=True, width="stretch", height=min(36 * len(df) + 40, 640), column_config=konf,
                          on_select="rerun", selection_mode="single-row", key=key)
        return list(ev.selection.rows) if hasattr(ev, "selection") and isinstance(ev.selection.rows, list) else []
    except TypeError:
        st.dataframe(df, hide_index=True, width="stretch", column_config=konf)
        return []


def _bevaka_knapp(ticker, listor, key):
    with st.popover("⭐ Lägg i bevakningslista"):
        namn = st.selectbox("Lista", list(listor) + ["Ny lista …"], key=f"bev_val_{key}")
        if namn == "Ny lista …":
            namn = st.text_input("Namn på ny lista", key=f"bev_ny_{key}").strip().replace("|", "").replace("~", "")
        if st.button("Lägg till", key=f"bev_lagg_{key}", disabled=not namn):
            ny = {k: list(t) for k, t in listor.items()}
            ny.setdefault(namn, [])
            if ticker not in ny[namn]:
                ny[namn].append(ticker)
            _spara_listor(ny)
            st.success(f"{ticker} lagd i {namn}. Bokmärk sidan så sparas listan.")


# ---------- Marknadsval ----------

def _marknadsoversikt(vald):
    trender = {}
    for m in M.MARKNADER:
        kod, s = _marknadsindex(m)
        trender[m] = (kod, SG.marknadstrend(s))
    rader = [list(M.MARKNADER)[:5], list(M.MARKNADER)[5:]]
    for rad in rader:
        kol = st.columns(5)
        for k, m in zip(kol, rad):
            kod, t = trender[m]
            info = M.MARKNADER[m]
            if t:
                k.markdown(f"<div class='pi-mk {'vald' if m == vald else ''}'><div class='n'>{info['flagga']} {html.escape(m)}</div>"
                           f"<span class='b' style='background:{t['farg']}'>{t['trend'].upper()}</span>"
                           f"<div class='x'>{html.escape(info['indexnamn'])} {_pct(t['avst200'], 1)} mot SMA 200 · 3 mån {_pct(t['m3'])}</div></div>",
                           unsafe_allow_html=True)
            else:
                k.markdown(f"<div class='pi-mk {'vald' if m == vald else ''}'><div class='n'>{info['flagga']} {html.escape(m)}</div>"
                           f"<div class='x'>Indexdata saknas</div></div>", unsafe_allow_html=True)
    return trender


def _banner(marknad, antal, trend_info):
    kod, t = trend_info if trend_info else (None, None)
    info = M.MARKNADER.get(marknad, {"flagga": "⭐", "indexnamn": "", "valuta": ""})
    if t:
        st.markdown(
            f"<div class='pi-banner' style='--f:{t['farg']}'>"
            f"<div style='display:flex;flex-wrap:wrap;justify-content:space-between;gap:10px;align-items:baseline'>"
            f"<div style='font-size:26px;font-weight:800;color:#0E1726'>{info['flagga']} {html.escape(marknad)} "
            f"<span style='font-size:15px;font-weight:600;color:#5B6577'>Large & Mid Cap · {antal} bolag · {html.escape(info['valuta'])}</span></div>"
            f"<div style='font-size:20px;font-weight:800;color:{t['farg']}'>Marknadstrend: {t['trend'].upper()}</div></div>"
            f"<div style='font-size:14px;color:#303B4F;margin-top:6px'>{html.escape(info['indexnamn'])} ({html.escape(kod or '')}): "
            f"{_pct(t['avst200'], 1)} mot SMA 200 · {_pct(t['avst50'], 1)} mot SMA 50 · SMA 200 lutar {_pct(t['lutning'], 1)} · "
            f"1 mån {_pct(t['m1'], 1)} · 3 mån {_pct(t['m3'], 1)} · 12 mån {_pct(t['m12'], 0)} · RSI {t['rsi']:.0f}</div>"
            f"<div style='font-size:14px;color:#5B6577;margin-top:4px'>{html.escape(TOLKNING[t['trend']])}</div></div>",
            unsafe_allow_html=True)
    else:
        st.markdown(f"<div class='pi-banner' style='--f:#9AA3B2'><div style='font-size:24px;font-weight:800'>{info['flagga']} "
                    f"{html.escape(marknad)} <span style='font-size:15px;color:#5B6577'>{antal} bolag</span></div>"
                    f"<div style='font-size:14px;color:#5B6577'>Blandad lista – marknadstrenden visas per aktie under Teknisk analys "
                    f"(signalen Marknad).</div></div>", unsafe_allow_html=True)


# ---------- Teknisk analys ----------

def _st(r, k):
    return (r["signaler"].get(k) or {}).get("status")


UPPSATTNINGAR = {
    "Alla aktier": ("Alla aktier i marknaden, sorterade efter teknisk poäng.", lambda r: True),
    "Köpläge i upptrend": ("Stigande trend (kurs > SMA 50 > SMA 200) och en svacka: RSI under 45, rekyl senaste månaden eller nära stöd.",
                           lambda r: _st(r, "sma") == 1 and (_st(r, "rsi") == 1 or _st(r, "reversal") == 1 or _st(r, "stod") == 1)),
    "Momentum och utbrott": ("Starkare än index, nära 52-veckors högsta och i stigande trend.",
                             lambda r: _st(r, "rs") == 1 and _st(r, "hog52") == 1 and _st(r, "sma") == 1),
    "Översålda": ("RSI under 30 – kraftigt nedtryckta. Kräver bekräftelse innan köp.", lambda r: (r["rsi"] or 100) < 30),
    "MACD-vändning": ("MACD har korsat upp senaste 5 dagarna och trenden är inte fallande.",
                      lambda r: bool(r["macd_korsupp"]) and _st(r, "sma") != -1),
    "Positiv candlestick": ("Hammer eller Bullish engulfing de senaste 3 dagarna.", lambda r: _st(r, "candle") == 1),
    "Undvik – nedtrend": ("Kurs < SMA 50 < SMA 200. Bra att veta vilka du ska låta bli.", lambda r: _st(r, "sma") == -1),
}
FARGPRICK = {"#0F766E": "🟢", "#2F8F83": "🟢", "#A16207": "🟡", "#C2410C": "🟠", "#B42318": "🔴", "#6B7280": "⚪"}


def _grupprickar(r, grupp):
    return "".join(SG.PRICKAR[_st(r, k)] for k in SG.TEKNISKA if SG.SIGNALER[k][1] == grupp)


def _flik_teknisk(rader, listor):
    n_sig = len(SG.TEKNISKA)
    for r in rader:
        r["lage_text"], r["lage_farg"] = SG.klartext(r["signaler"])
    # 1. Färdiga uppsättningar
    st.markdown("**Vad letar du efter?**")
    preset = _segment("Uppsättning", list(UPPSATTNINGAR), "tk_preset")
    st.caption(UPPSATTNINGAR[preset][0])
    # 2. Egna filter (valfria)
    with st.expander("Egna filter"):
        f1, f2, f3 = st.columns(3)
        with f1:
            namn = {SG.SIGNALER[k][0]: k for k in SG.TEKNISKA}
            krav = [namn[v] for v in _pills("Måste vara gröna", list(namn), "tk_krav", "Bara aktier där alla valda signaler är gröna.")]
        with f2:
            min_p = st.slider("Minsta teknisk poäng", -n_sig, n_sig, -n_sig, key="tk_minp", help="Gröna minus röda signaler.")
            rsi_lo, rsi_hi = st.slider("RSI mellan", 0, 100, (0, 100), key="tk_rsi")
        with f3:
            macd = st.selectbox("MACD", ["Alla", "Över signallinjen", "Korsat upp senaste 5 dagarna", "Under signallinjen"], key="tk_macd")
            min_tr = st.number_input("Minsta Trendbetyg", 0.0, 5.0, 0.0, 0.5, key="tk_trend", help=BT.BESKRIVNING["Trend"])
            min_rk = st.number_input("Minsta Riskbetyg (högre = lägre risk)", 0.0, 5.0, 0.0, 0.5, key="tk_risk", help=BT.BESKRIVNING["Risk"])

    def klarar(r):
        if not UPPSATTNINGAR[preset][1](r):
            return False
        if any(_st(r, k) != 1 for k in krav) or (min_p > -n_sig and r["poang"] < min_p):
            return False
        if r["rsi"] is not None and not (rsi_lo <= r["rsi"] <= rsi_hi):
            return False
        if (macd == "Över signallinjen" and not r["macd_over"]) or (macd == "Korsat upp senaste 5 dagarna" and not r["macd_korsupp"]) \
                or (macd == "Under signallinjen" and r["macd_over"] is not False):
            return False
        return not ((min_tr and (r["trend"] or 0) < min_tr) or (min_rk and (r["risk"] or 0) < min_rk))
    traffar = [r for r in rader if klarar(r)]
    st.session_state["tk_traffar"] = [r["ticker"] for r in traffar]

    # 3. Nyckeltal för marknaden
    k = st.columns(4)
    _kpi(k[0], "Träffar", f"{len(traffar)} av {len(rader)}", preset)
    bredd = np.mean([1 if (r["signaler"]["sma"]["varde"] or 0) > 0 else 0 for r in rader]) if rader else 0
    _kpi(k[1], "Marknadsbredd", _pct(bredd, 0, False), "andel aktier över SMA 200")
    _kpi(k[2], "I köpläge", sum(1 for r in rader if "köpläge" in r["lage_text"]), "upptrend med svacka")
    _kpi(k[3], "I nedtrend", sum(1 for r in rader if r["lage_text"].startswith("Nedtrend")), "kurs < SMA 50 < SMA 200")
    st.write("")

    # 4. Tabellen
    c1, c2, c3 = st.columns([2.2, 1.2, 1])
    with c1:
        visa = _sokfilter(traffar, "tk_sok")
    sortera = c2.selectbox("Sortera", ["Teknisk poäng", "Trendbetyg", "RSI (lägst först)", "1 mån", "3 mån"], key="tk_sort",
                           label_visibility="collapsed")
    alla_sig = c3.toggle("Visa varje signal", key="tk_alla")
    if not visa:
        st.info("Ingen aktie matchar. Välj en annan uppsättning eller ta bort ett filter – ibland är det klokt att inte köpa.")
        return
    nyckel = {"Teknisk poäng": lambda r: -r["poang"], "Trendbetyg": lambda r: -(r["trend"] or 0),
              "RSI (lägst först)": lambda r: r["rsi"] if r["rsi"] is not None else 999,
              "1 mån": lambda r: -(r["m1"] or -9), "3 mån": lambda r: -(r["m3"] or -9)}[sortera]
    visa = sorted(visa, key=nyckel)
    rad = []
    for r in visa:
        x = {"Namn": _namn(r), "Kurs": r["pris"], "1 mån": (r["m1"] or 0) * 100,
             "Läge": f"{FARGPRICK.get(r['lage_farg'], '⚪')} {r['lage_text']}", "Poäng": r["poang"],
             "Momentum": _grupprickar(r, "Momentum"), "Trend": _grupprickar(r, "Trend"), "Timing": _grupprickar(r, "Timing"),
             "RSI": r["rsi"], "MACD": ("↑ korsat upp" if r["macd_korsupp"] else "över" if r["macd_over"] else "under" if r["macd_over"] is False else "–"),
             "Candlestick": f"{SG.PRICKAR[_st(r, 'candle')]} {r['signaler']['candle']['varde'] or '–'}",
             "Marknad": SG.PRICKAR[_st(r, "marknad")], "Trendbetyg": _stj(r["trend"])}
        if alla_sig:
            x.update({SG.SIGNALER[kk][0]: SG.PRICKAR[_st(r, kk)] for kk in SG.TEKNISKA})
        rad.append(x)
    df = pd.DataFrame(rad)
    gr_help = lambda g: " · ".join(SG.SIGNALER[kk][0] for kk in SG.TEKNISKA if SG.SIGNALER[kk][1] == g)
    konf = {"Kurs": st.column_config.NumberColumn(format="%.2f"), "1 mån": st.column_config.NumberColumn(format="%+.1f %%"),
            "Läge": st.column_config.TextColumn(help="Sammanfattning i klartext av trend, RSI, rekyl och stöd."),
            "Poäng": st.column_config.ProgressColumn("Teknisk poäng", min_value=-n_sig, max_value=n_sig, format="%d",
                                                     help="Gröna minus röda av alla tekniska signaler."),
            "Momentum": st.column_config.TextColumn(help=gr_help("Momentum")), "Trend": st.column_config.TextColumn(help=gr_help("Trend")),
            "Timing": st.column_config.TextColumn(help=gr_help("Timing")), "RSI": st.column_config.NumberColumn(format="%.0f", help=SG.SIGNALER["rsi"][2]),
            "MACD": st.column_config.TextColumn(help=SG.SIGNALER["macd"][2]),
            "Candlestick": st.column_config.TextColumn(help=SG.SIGNALER["candle"][2]),
            "Marknad": st.column_config.TextColumn(help=SG.SIGNALER["marknad"][2], width="small"),
            "Trendbetyg": st.column_config.TextColumn(help=BT.BESKRIVNING["Trend"])}
    if alla_sig:
        konf.update({SG.SIGNALER[kk][0]: st.column_config.TextColumn(help=SG.SIGNALER[kk][2], width="small") for kk in SG.TEKNISKA})
    val = _valj_rad(df, konf, f"tk_tab_{int(alla_sig)}")
    st.caption("Prickarna i Momentum, Trend och Timing visar varje signal i gruppen (🟢 grön · ⚪ neutral · 🔴 röd · ▫️ saknas) – "
               "håll muspekaren över rubriken för vilka. Klicka på en rad för diagram och detaljer.")

    # 5. Detaljer för vald aktie
    r = visa[val[0]] if val else visa[0]
    st.divider()
    st.markdown(f"### {html.escape(r['namn'])} <span style='font-size:16px;color:#5B6577'>({r['ticker']})</span> "
                f"<span style='font-size:14px;font-weight:700;padding:4px 10px;border-radius:999px;color:#FFFFFF;background:{r['lage_farg']}'>"
                f"{html.escape(r['lage_text'])}</span>", unsafe_allow_html=True)
    v, h = st.columns([1.6, 1])
    with v:
        egen = st.session_state.get("sc_egna_index", {}).get(r["ticker"])
        if egen is not None:
            st.line_chart(egen["Close"].iloc[-500:], height=420)
            st.caption("Egen beräkning: likaviktat kursindex (snittet av medlemmarnas dagliga kursförändring, utan utdelningar). "
                       "Aktieanalys finns inte för egna index.")
        else:
            tv.diagram(r["ticker"], hojd=560)
        c = st.columns(3)
        c[0].button("📄 Aktieanalys", key="tk_oppna", on_click=_oppna, args=(r["ticker"], "oversikt"))
        c[1].button("📈 Full teknisk analys", key="tk_tek", on_click=_oppna, args=(r["ticker"], "teknisk"))
        with c[2]:
            _bevaka_knapp(r["ticker"], listor, "tk")
    with h:
        g = st.columns(3)
        for kol, (rub, gr) in zip(g, [("Momentum", "Momentum"), ("Trend", "Trend"), ("Timing", "Timing")]):
            gron, rod, n = SG.gruppsumma(r["signaler"], gr)
            kol.markdown(f"<div class='pi-kpi'><div class='t'>{rub}</div><div class='v'>{gron}/{n}</div><div class='s'>gröna"
                         f"{f' · {rod} röda' if rod else ''}</div></div>", unsafe_allow_html=True)
        st.markdown(f"**Teknisk poäng {r['poang']:+d} av {r['n_signaler']}**")
        _signalpanel(r["signaler"], SG.TEKNISKA)


# ---------- Fundamenta ----------

def _hamta_fund(tickers):
    rader = [None] * len(tickers)
    prog = st.progress(0.0, text="Hämtar fundamenta …")
    try:
        from streamlit.runtime.scriptrunner import add_script_run_ctx, get_script_run_ctx
        ctx = get_script_run_ctx()
    except Exception:
        ctx = add_script_run_ctx = None
    with ThreadPoolExecutor(max_workers=4, initializer=(lambda: add_script_run_ctx(None, ctx)) if ctx else None) as ex:
        for klara, (i, r) in enumerate(ex.map(lambda it: (it[0], _fund(it[1])), enumerate(tickers)), start=1):
            rader[i] = r
            prog.progress(klara / len(tickers), text=f"Hämtar {tickers[i]} … ({klara} av {len(tickers)})")
    prog.empty()
    return rader


def _flik_fundamenta(tek_rader, listor):
    traffar = st.session_state.get("tk_traffar") or [r["ticker"] for r in tek_rader]
    poang = {r["ticker"]: r["poang"] for r in tek_rader}
    c1, c2 = st.columns([2, 1])
    kalla = c1.radio("Vilka bolag?", [f"Träffar från Teknisk analys ({len(traffar)})", "De bästa på teknisk poäng"],
                     horizontal=True, key="fu_kalla", label_visibility="collapsed")
    lista = traffar if kalla.startswith("Träffar") else [r["ticker"] for r in sorted(tek_rader, key=lambda r: -r["poang"])]
    lista = sorted(lista, key=lambda t: -poang.get(t, -99))[:MAX_FUND]
    if c2.button(f"📊 Hämta fundamenta ({len(lista)} bolag)", type="primary", width="stretch"):
        st.session_state["fu_kor"] = tuple(lista)
    st.caption(f"Fundamenta hämtas bolag för bolag (cirka 2–4 sekunder styck, sedan sparat i 6 timmar). Högst {MAX_FUND} åt gången – "
               "de med högst teknisk poäng väljs först.")
    if not st.session_state.get("fu_kor"):
        st.info("Klicka på Hämta fundamenta.")
        return
    rader = [r for r in _hamta_fund(list(st.session_state["fu_kor"])) if r and r.get("ok")]
    namnkarta = {r["ticker"]: r["namn"] for r in tek_rader}
    for r in rader:
        r["namn"] = r.get("namn") or namnkarta.get(r["ticker"], r["ticker"])
    if not rader:
        st.warning("Ingen fundamental data hittades.")
        return
    vanster, hoger = st.columns([1, 3.3])
    with vanster:
        with st.container(border=True):
            st.markdown("**Fundamentala filter**")
            minsta = {}
            kk = st.columns(2)
            for i, f in enumerate(["Vinst", "Kvalitet", "Värdering", "Fundamenta"]):
                minsta[f] = kk[i % 2].number_input(f, 0.0, 5.0, 0.0, 0.5, key=f"fu_min_{f}", help=BT.BESKRIVNING[f])
            namn = {SG.SIGNALER[k][0]: k for k in SG.FUNDAMENTALA}
            krav = [namn[v] for v in _pills("Måste vara gröna", list(namn), "fu_krav")]
            sektorer = sorted({r["sektor"] for r in rader})
            val_sekt = st.multiselect("Sektor", sektorer, default=sektorer, key="fu_sektor")
            val_lista = st.multiselect("Börslista", ["Large Cap", "Mid Cap", "Small Cap", "–"], default=["Large Cap", "Mid Cap", "–"],
                                       key="fu_lista", help="Uppskattad från börsvärdet: Large Cap ≥ 1 mdr EUR, Mid Cap ≥ 150 mn EUR. "
                                                            "Small Cap är bortvalt från start.")
    urval = [r for r in rader if r["sektor"] in val_sekt and r["borslista"] in val_lista]
    n_filter = sum(1 for x in minsta.values() if x) + len(krav)
    tr = [r for r in urval if S.klarar_betyg(r, minsta) and all(r["signaler"][k]["status"] == 1 for k in krav)]
    with hoger:
        k = st.columns(4)
        _kpi(k[0], "Bolag", len(urval), f"{len(rader)} hämtade")
        _kpi(k[1], "Klarar filtren", len(tr) if n_filter else "–", f"{n_filter} filter aktiva" if n_filter else "Inga filter valda")
        snitt = lambda f: np.mean([r["betyg"][f] for r in urval if r["betyg"][f] is not None] or [0])
        _kpi(k[2], "Snitt Fundamenta", f"{snitt('Fundamenta'):.1f}".replace(".", ","), "av 5")
        _kpi(k[3], "Snitt Värdering", f"{snitt('Värdering'):.1f}".replace(".", ","), "av 5 (högre = billigare)")
        st.write("")
        c1, c2, c3 = st.columns([1.6, 1.3, 1])
        with c1:
            vy = _segment("Visa", ["Betyg och signaler", "Nyckeltal"], "fu_vy")
        sortera = c2.selectbox("Sortera", ["Fundamenta", "Vinst", "Kvalitet", "Värdering", "Risk"], key="fu_sort", label_visibility="collapsed")
        bara = c3.toggle("Bara träffar", value=bool(n_filter), key="fu_bara", disabled=not n_filter)
        visa = _sokfilter(tr if (n_filter and bara) else urval, "fu_sok")
        if not visa:
            st.info("Inget bolag matchar.")
            return
        visa = sorted(visa, key=lambda r: -(r["betyg"].get(sortera) or 0))
        if vy == "Betyg och signaler":
            df = pd.DataFrame([{"Namn": _namn(r), "Sektor": r["sektor"], "Börslista": r["borslista"],
                                **{f: _stj(r["betyg"][f]) for f in ["Vinst", "Kvalitet", "Värdering", "Risk", "Fundamenta"]},
                                **{SG.SIGNALER[k][0]: SG.PRICKAR[r["signaler"][k]["status"]] for k in SG.FUNDAMENTALA}} for r in visa])
            konf = {f: st.column_config.TextColumn(help=BT.BESKRIVNING[f]) for f in BT.FAKTORER if f != "Trend"}
            konf.update({SG.SIGNALER[k][0]: st.column_config.TextColumn(help=SG.SIGNALER[k][2], width="small") for k in SG.FUNDAMENTALA})
        else:
            valda = st.multiselect("Kolumner", list(N.MATT), default=STANDARDKOLUMNER, format_func=lambda x: N.MATT[x][0], key="fu_kol")
            rad = []
            for r in visa:
                x = {"Namn": _namn(r)}
                for kk_ in valda:
                    v_ = r["nyckeltal"].get(kk_)
                    typ = N.MATT[kk_][2]
                    x[N.MATT[kk_][0]] = None if v_ is None else (v_ * 100 if typ == "pct" else v_ / 1e6 if typ == "belopp" else v_)
                rad.append(x)
            df = pd.DataFrame(rad)
            konf = {N.MATT[kk_][0]: st.column_config.NumberColumn(N.MATT[kk_][0], help=N.MATT[kk_][4],
                    format="%.1f %%" if N.MATT[kk_][2] == "pct" else "%.0f mn" if N.MATT[kk_][2] == "belopp" else "%.2f") for kk_ in valda}
        val = _valj_rad(df, konf, f"fu_tab_{vy}")
        st.caption("★ = betyg 1–5. Risk: högre = lägre risk. Nyckeltal: senaste 12 månader, värderingstal på dagens kurs.")
    r = visa[val[0]] if val else visa[0]
    st.divider()
    st.markdown(f"### {html.escape(r['namn'])} <span style='font-size:16px;color:#5B6577'>({r['ticker']}) · {html.escape(r['sektor'])} · "
                f"{html.escape(r['borslista'])}</span>", unsafe_allow_html=True)
    st.markdown(" ".join(f"<span style='display:inline-block;margin:0 8px 6px 0;padding:5px 10px;border-radius:999px;background:#FFF7E8;"
                         f"border:1px solid #F3D99B;font-size:13px'><b>{f}</b> <span style='color:#E8A33D'>{BT.stjarnor(r['betyg'][f])}</span> "
                         f"{'' if r['betyg'][f] is None else str(r['betyg'][f]).replace('.', ',')}</span>" for f in BT.FAKTORER),
                unsafe_allow_html=True)
    v, h = st.columns([1.2, 1])
    with v:
        nt = r["nyckeltal"]
        nyck = ["pe", "ev_ebit", "ps", "roic", "ebit_m", "rev_g", "eps_g", "nd_ebitda", "direkt"]
        st.dataframe(pd.DataFrame([{"Nyckeltal": N.MATT[x][0], "Värde": "–" if nt.get(x) is None else
                                    (_pct(nt[x], 1, False) if N.MATT[x][2] == "pct" else f"{nt[x]:.1f}".replace(".", ","))} for x in nyck]),
                     hide_index=True, width="stretch")
        c = st.columns(3)
        c[0].button("📄 Aktieanalys", key="fu_oppna", on_click=_oppna, args=(r["ticker"], "oversikt"))
        c[1].button("💰 Fair value", key="fu_fv", on_click=_oppna, args=(r["ticker"], "fairvalue"))
        with c[2]:
            _bevaka_knapp(r["ticker"], listor, "fu")
    with h:
        _signalpanel(r["signaler"], SG.FUNDAMENTALA)


# ---------- Huvudvyn ----------

INDEXVAL, SCVAL = "📊 Index och råvaror", "📋 Signalcenter-lista"
MAX_LISTA = 600
USA_SEKTORER = {"XLK": "Teknik (S&P 500 Information Technology)", "XLF": "Finans (Financials)", "XLV": "Hälsovård (Health Care)",
                "XLE": "Energi (Energy)", "XLI": "Industri (Industrials)", "XLY": "Sällanköp (Consumer Discretionary)",
                "XLP": "Dagligvaror (Consumer Staples)", "XLU": "Kraftförsörjning (Utilities)", "XLB": "Material (Materials)",
                "XLRE": "Fastigheter (Real Estate)", "XLC": "Kommunikation (Communication Services)"}
BREDA_RESERV = {"^GSPC": "S&P 500", "^NDX": "Nasdaq 100", "^DJI": "Dow Jones", "^RUT": "Russell 2000", "^OMX": "OMXS30",
                "^OMXSPI": "OMX Stockholm PI", "OSEBX.OL": "Oslo Børs Benchmark", "^OMXC25": "OMXC25", "^GDAXI": "DAX",
                "^FTSE": "FTSE 100", "^FCHI": "CAC 40", "^STOXX50E": "Euro Stoxx 50", "^N225": "Nikkei 225", "^HSI": "Hang Seng"}
SVENSKA_STORLEKAR = ["OMXSPI", "Large Cap", "Mid Cap", "Small Cap", "First North"]


def _indexurval(reg):
    grupper = ["Globala index", "USA:s sektorer", "Sverige: Large, Mid och Small Cap", "Råvaror", "Kryptovaluta", "Valutapar", "ETF"]
    if reg is None:
        grupper = ["Globala index", "USA:s sektorer"]
    try:
        valda = st.pills("Vad vill du screena?", grupper, selection_mode="multi", default=["Globala index", "USA:s sektorer"],
                         key="sc_indexgrupper")
    except Exception:
        valda = st.multiselect("Vad vill du screena?", grupper, default=["Globala index", "USA:s sektorer"], key="sc_indexgrupper")
    valda = valda or ["Globala index"]
    namnkarta, egna = {}, {}
    for g in valda:
        if g == "Globala index":
            namnkarta.update(reg.globala_med_symbol() if reg else BREDA_RESERV)
        elif g == "USA:s sektorer":
            namnkarta.update({t: f"🇺🇸 {n}" for t, n in USA_SEKTORER.items()})
        elif g.startswith("Sverige"):
            for l in SVENSKA_STORLEKAR:
                if l in reg.borslistor:
                    t = f"LIKA:{l}"
                    namnkarta[t] = f"🇸🇪 {l} likaviktat (egen beräkning, {reg.borslistor[l]['antal']} aktier)"
                    egna[t] = l
        else:
            typ = {"Råvaror": ["Råvaror"], "Kryptovaluta": ["Kryptovaluta"], "Valutapar": ["Valutapar"], "ETF": ["ETF"]}[g]
            namnkarta.update(reg.instrument_av_typ(typ))
    st.caption("USA:s sektorer mäts med sektorfonderna (SPDR), som följer S&P 500:s sektorindex. Svenska Large, Mid och Small Cap "
               "räknas fram från din Signalcenter-export (likaviktat, utan utdelning) – första gången tar det upp till en minut.")
    return f"📊 {', '.join(valda)}", list(namnkarta), namnkarta, egna


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def _egna_index(egna: dict):
    reg = SC.register()
    ut = {}
    for t, l in egna.items():
        medl = tuple(sorted(reg.lista_symboler(l)))
        k = vy_strategier._kurser(medl)
        ser = {s: df["Close"] for s, df in k.items() if df is not None and "Close" in df and len(df) > 50}
        if not ser:
            continue
        p = pd.DataFrame(ser).sort_index()
        ret = p.pct_change(fill_method=None).clip(-0.5, 1.0)
        snitt = ret.mean(axis=1, skipna=True).fillna(0)
        antal = ret.notna().sum(axis=1)
        snitt = snitt[antal >= max(5, int(0.3 * len(ser)))]
        close = 100 * (1 + snitt).cumprod()
        ut[t] = pd.DataFrame({"Close": close})
    return ut


def _hemmamarknad(tickers):
    if not tickers:
        return None
    from collections import Counter
    c = Counter(M.marknad_for(t) for t in tickers)
    m, n = c.most_common(1)[0]
    return m if m in M.MARKNADER and n >= 0.8 * len(tickers) else None


def visa():
    st.markdown(CSS, unsafe_allow_html=True)
    st.markdown("<div style='font-size:34px;font-weight:800;color:#0E1726'>Screening</div>"
                "<div style='color:#5B6577;margin-bottom:10px'>Välj marknad – se dess trend – screena tekniskt på hela marknaden och "
                "fundamentalt på de bästa.</div>", unsafe_allow_html=True)
    listor = _las_listor()
    reg = SC.register()
    alternativ = ([f"{m['flagga']} {n}" for n, m in M.MARKNADER.items()] + [INDEXVAL] + ([SCVAL] if reg else [])
                  + (["📋 Mitt urval"] if st.session_state.get("sc_urval") else []) + (["⭐ Bevakningslista"] if listor else []))
    forval = st.session_state.get("sc_marknad_senast", alternativ[0])
    val = _segment("Marknad", alternativ, "sc_marknad", default=forval if forval in alternativ else alternativ[0])
    st.session_state["sc_marknad_senast"] = val
    egna, idx_fast, ar_index = {}, None, False
    if val == "⭐ Bevakningslista":
        lnamn = st.selectbox("Lista", list(listor), key="sc_lista_val")
        marknad, tickers, namnkarta = f"⭐ {lnamn}", list(listor[lnamn]), {t: M.namn(t) for t in listor[lnamn]}
    elif val == INDEXVAL:
        marknad, tickers, namnkarta, egna = _indexurval(reg)
        ar_index = True
    elif val == SCVAL:
        lnamn = st.selectbox("Lista från Signalcenter", reg.screeninglistor(), key="sc_sclista",
                             help="Börslistor, aktier kopplade till globala index och urvalsfiler från din export. Bara aktier med symbol screenas.")
        namnkarta = reg.lista_symboler(lnamn)
        if len(namnkarta) > MAX_LISTA:
            st.caption(f"Listan har {len(namnkarta)} aktier – de första {MAX_LISTA} i listans ordning screenas. "
                       "Filtrera i läget 📋 Listor och välj ”Screena aktierna i urvalet” för ett eget urval.")
            namnkarta = dict(list(namnkarta.items())[:MAX_LISTA])
        marknad, tickers = f"📋 {lnamn}", list(namnkarta)
    elif val == "📋 Mitt urval":
        namnkarta = st.session_state["sc_urval"]
        marknad, tickers = "📋 Mitt urval", list(namnkarta)
    else:
        marknad = val.split(" ", 1)[1]
        namnkarta = M.MARKNADER[marknad]["bolag"]
        tickers = list(namnkarta)
    # Listor som helt hör till en marknad får marknadens index och trend
    hemma = _hemmamarknad(tickers) if marknad not in M.MARKNADER and not ar_index else None
    with st.expander("Marknadsöversikt – trenden på alla marknader", expanded=True):
        trender = _marknadsoversikt(marknad)
        st.caption("Upptrend = index över stigande SMA 200 · Nedtrend = under fallande SMA 200 · Sidled = blandat.")
    _banner(marknad, len(tickers), trender.get(marknad) if marknad in M.MARKNADER else (trender.get(hemma) if hemma else None))

    nyckel = (marknad, tuple(tickers))
    if st.button(f"▶ Kör screening – {marknad} ({len(tickers)} {'instrument' if ar_index else 'bolag'})", type="primary"):
        st.session_state["sc_kor"] = nyckel
        st.session_state.pop("fu_kor", None)
    if st.session_state.get("sc_kor") != nyckel:
        st.info("Klicka på Kör screening. Den tekniska screeningen av en hel marknad tar 10–30 sekunder.")
        return
    with st.spinner("Hämtar kurser för hela marknaden …"):
        verkliga = tuple(t for t in tickers if t not in egna)
        kurser = dict(_kurser(verkliga)) if verkliga else {}
        if egna:
            kurser.update(_egna_index(egna))
            st.session_state["sc_egna_index"] = {t: kurser[t] for t in egna if t in kurser}
        if marknad in M.MARKNADER:
            _, idx = _marknadsindex(marknad)
        elif hemma:
            _, idx = _marknadsindex(hemma)
        elif ar_index:
            idx = _index("^GSPC")
        else:
            idx = None
        rader = []
        for t in tickers:
            ix = idx if idx is not None else _index(BT.indexkod(t))
            r = S.teknisk_rad(t, kurser.get(t), ix, namnkarta.get(t, t))
            if r["ok"]:
                rader.append(r)
    saknas = [t for t in tickers if t not in {r["ticker"] for r in rader}]
    if saknas:
        st.caption(f"Saknar kursdata för {len(saknas)} av {len(tickers)}: {', '.join(saknas[:12])}{' …' if len(saknas) > 12 else ''}")
    if not rader:
        st.error("Ingen kursdata kunde hämtas.")
        return
    if ar_index:
        st.caption("Relativ styrka för index, råvaror och övriga instrument mäts mot S&P 500.")
    f1, f2, f3 = st.tabs(["📈 Teknisk analys", "📊 Fundamenta", "🎯 Strategier"])
    with f1:
        _flik_teknisk(rader, listor)
    with f2:
        if ar_index:
            st.info("Fundamenta finns inte för index, råvaror, valutor och krypto – använd Teknisk analys och Strategier.")
        else:
            _flik_fundamenta(rader, listor)
    with f3:
        mk = marknad if marknad in M.MARKNADER else hemma
        vy_strategier.flik(marknad, [r["ticker"] for r in rader], namnkarta, kurser, None if ar_index else idx,
                           M.MARKNADER[mk]["indexnamn"] if mk in M.MARKNADER else "", listor)
    if listor:
        with st.expander("Hantera bevakningslistor"):
            for n, t in listor.items():
                c = st.columns([3, 1])
                c[0].markdown(f"**{html.escape(n)}**: {', '.join(t) or '–'}")
                if c[1].button("Ta bort lista", key=f"bev_del_{n}"):
                    _spara_listor({k: v for k, v in listor.items() if k != n})
                    st.rerun()
    with st.expander("Så fungerar signalerna"):
        for g in SG.GRUPPER:
            st.markdown(f"**{g}**")
            for k, (nm, grupp, forkl, forsk) in SG.SIGNALER.items():
                if grupp == g:
                    st.markdown(f"- **{nm}** {'(teknisk)' if k in SG.TEKNISKA else '(fundamenta)'} – {forkl} *({forsk})*")
        st.caption("Marknadslistorna (Large & Mid Cap) finns i marknader.py och kan ändras. Sektortrenden mäts med amerikanska "
                   "sektorfonder som global proxy. Testa kombinationer i Backtest innan du litar på dem.")
