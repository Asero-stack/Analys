"""Listor från NeuroQuant Signalcenter: läser exportfilen, bygger uppslag, filtrerar och kontrollerar.

Källdata ändras aldrig. Nya exporter läggs som nya filer (signalcenter_ÅÅÅÅ-MM-DD.json eller signalcenter_data.json);
den med senast datum används. Saknade värden förblir None. Symbolen behålls exakt som i exporten – en notation för
Yahoo ligger i ett eget fält (yahoo).
"""
import glob
import json
import os
import re

import pandas as pd

MAPP = os.path.dirname(os.path.abspath(__file__))
OKANT = "Okänt / saknas"
FRAN_EXPORT, TOLKAD, EXTERN = "Från export", "Tolkad", "Extern matchning"
STATUS_ETIKETT = {"Separat fil": FRAN_EXPORT, "Tolkad ur fil 10": TOLKAD, "Extern delmatchning": EXTERN}
ICKE_AKTIER = {"ETF", "ETP", "Aktieindex", "Sektorindex", "Indextermin", "Kryptovaluta", "Valutapar", "Valutaterminspunkter",
               "Råvaror", "Fond", "Fond / trust", "Strategiindex / serie", "Övrig serie"}
REGION_ALIAS = {"Spain": "Spanien"}
# Symboler i exporten som Yahoo skriver annorlunda (originalet behålls i fältet symbol)
YAHOO = {"OMXS30.ST": "^OMX", "OMXSPI.ST": "^OMXSPI"}
# Börslistornas marknad, för trend och index i screeningen
LISTA_MARKNAD = {"OMXSPI": "Stockholm", "Large Cap": "Stockholm", "Mid Cap": "Stockholm", "Small Cap": "Stockholm",
                 "First North": "Stockholm", "Spotlight Stock Market": "Stockholm", "NGM": "Stockholm", "Nordic SME": "Stockholm",
                 "S&P 500": "USA", "OMXHPI": "Helsingfors", "OMXCPI": "Köpenhamn", "OSEAX": "Oslo"}


def _hitta_fil():
    filer = glob.glob(os.path.join(MAPP, "signalcenter*.json")) + glob.glob(os.path.join(MAPP, "data", "signalcenter*.json"))
    if not filer:
        return None
    def datum(f):
        try:
            with open(f, encoding="utf-8") as fh:
                return json.load(fh).get("datum", "")
        except Exception:
            return ""
    return max(filer, key=lambda f: (datum(f), os.path.getmtime(f)))


class Register:
    """Hela exporten med uppslag i båda riktningar."""

    def __init__(self, sokvag=None):
        self.fil = sokvag or _hitta_fil()
        if not self.fil:
            raise FileNotFoundError("signalcenter_data.json saknas")
        with open(self.fil, encoding="utf-8") as fh:
            self.d = json.load(fh)
        d = self.d
        self.datum = d.get("datum")
        self.menyer = d["menyer"]
        kol = d["kolumner"]
        tab = pd.DataFrame(d["instrument"], columns=kol, dtype=object)
        self.tab = tab.where(pd.notna(tab), None).set_index("id", drop=False)
        self.tab.index = self.tab.index.astype(int)
        self.exporter = d["exporter"]
        self.borslistor = d["börslistor"]
        self.globala = d["globala_index"]
        self.bildserie = d["bildserie"]
        self.fil10_utan = d.get("fil_10_svenska_utan_delmarknad", [])
        t = self.tab
        t["yahoo"] = [YAHOO.get(s, s) if s else None for s in t["symbol"]]
        regioner = set(self.menyer["Region"])
        t["region"] = pd.Series([m if m in regioner else None for m in t["noteringsmarknad_förslag"]], index=t.index, dtype=object)
        t["ar_aktie"] = t["typ_förslag"] == "Aktier"
        # Sektorval: rätt grupp (Sverige för svenska noteringar, annars Utlandet). Bransch ger ett extra val.
        sv, ut = set(self.menyer["Sektor"]["Sverige"]), set(self.menyer["Sektor"]["Utlandet"])
        val, omatchade = [], []
        for i, m, s, b in zip(t["id"], t["noteringsmarknad_förslag"], t["sektor_förslag"], t["bransch_förslag"]):
            grupp, meny = ("Sverige", sv) if m == "Sverige" else ("Utlandet", ut)
            v = []
            for x in (s, b):
                if x:
                    if x in meny:
                        v.append(f"{grupp} / {x}")
                    else:
                        omatchade.append((i, grupp, x))
            val.append(tuple(dict.fromkeys(v)))
        t["sektorval"] = val
        self.omatchade_sektorer = omatchade
        # Omvända kopplingar
        self.i_export = {}
        for e in self.exporter:
            for pos, i in enumerate(e["id_i_filordning"], 1):
                self.i_export.setdefault(i, []).append((e["nr"], pos))
        self.i_lista = {}
        for namn, l in self.borslistor.items():
            for i in l.get("id") or []:
                self.i_lista.setdefault(i, []).append(namn)
        self.i_index = {}
        for g in self.globala:
            for i in g.get("träffar") or []:
                self.i_index.setdefault(i, []).append(g["id"])
        self.i_bild = {b["id"]: b["nr"] for b in self.bildserie}
        t["borslistor"] = [tuple(self.i_lista.get(i, ())) for i in t["id"]]
        t["filer"] = [tuple(nr for nr, _ in self.i_export.get(i, ())) for i in t["id"]]
        t["sok"] = [" ".join(x for x in (n, s, isin, r, REGION_ALIAS.get(r, ""), ty) if isinstance(x, str) and x).lower()
                    for n, s, isin, r, ty in zip(t["namn"], t["symbol"], t["isin"], t["region"], t["typ_förslag"])]

    # ---------- Menyalternativ ----------
    def borslista_alternativ(self):
        ut = []
        for grupp, namn in self.menyer["Börslista"].items():
            ut += [f"{grupp} / {n}" for n in namn]
        return ut

    def sektor_alternativ(self):
        return [f"{g} / {s}" for g, l in self.menyer["Sektor"].items() for s in l]

    # ---------- Filtrering ----------
    def filtrera(self, kategori=(), region=(), sektor=(), borslista=(), exkludera=(), endast_aktier=False, sok="",
                 symboler=None):
        """Union inom ett filter, OCH mellan filter, Exkludera sist. Tomt filter begränsar inte. Returnerar unika id."""
        t = self.tab
        m = pd.Series(True, index=t.index)
        if endast_aktier:
            m &= t["ar_aktie"]
        if kategori:
            k = set(kategori)
            mm = t["typ_förslag"].isin(k)
            if OKANT in k:
                mm |= t["typ_förslag"].isna()
            m &= mm
        if region:
            r = set(region)
            mm = t["region"].isin(r)
            if OKANT in r:
                mm |= t["region"].isna()
            m &= mm
        if sektor:
            s = set(sektor)
            m &= t["sektorval"].map(lambda v: (not v and OKANT in s) or any(x in s for x in v))
        if borslista:
            ids = set()
            for b in borslista:
                if b == OKANT:
                    ids |= set(t.index[t["borslistor"].map(len) == 0])
                else:
                    ids |= set(self.borslistor[b.split(" / ", 1)[-1]].get("id") or [])
            m &= t.index.isin(ids)
        if symboler is not None:
            m &= t["symbol"].isin(set(symboler)) | t["yahoo"].isin(set(symboler))
        if sok:
            ord_ = [w for w in re.split(r"\s+", sok.lower().strip()) if w]
            ord_ = [{"spanien": "spain"}.get(w, w) for w in ord_]
            for w in ord_:
                m &= t["sok"].str.contains(re.escape(w), regex=True)
        ut = t.index[m]
        if exkludera:
            bort = set()
            for b in exkludera:
                bort |= set(self.borslistor[b.split(" / ", 1)[-1]].get("id") or [])
            ut = [i for i in ut if i not in bort]
        return list(dict.fromkeys(ut))

    # ---------- Tabeller ----------
    def tabell(self, ids):
        t = self.tab.loc[list(ids)]
        return pd.DataFrame({
            "Namn": t["namn"], "Symbol": t["symbol"], "ISIN": t["isin"], "Typ (tolkad)": t["typ_förslag"],
            "Marknad (tolkad)": t["noteringsmarknad_förslag"], "Sektor (tolkad)": t["sektor_förslag"],
            "Bransch (tolkad)": t["bransch_förslag"], "Börslistor": t["borslistor"].map(lambda v: ", ".join(v) or None),
            "Datakälla": t["filer"].map(lambda v: "Fil " + ", ".join(map(str, v)) if v else None),
            "Sektorkälla": t["sektorkälla"], "id": t["id"]})

    def var_finns(self, i):
        """Alla filer, listor, index och referenser där ett instrument förekommer."""
        rad = []
        for nr, pos in self.i_export.get(i, []):
            e = self.exporter[nr]
            rad.append({"Var": f"Fil {nr}: {e['rubrik']}", "Typ": "Export", "Position": f"{pos} (Excelrad {pos + 1})",
                        "Etikett": FRAN_EXPORT, "Metod": e["fil"]})
        for namn in self.i_lista.get(i, []):
            l = self.borslistor[namn]
            rad.append({"Var": namn, "Typ": "Börslista", "Position": f"{(l.get('id') or []).index(i) + 1} av {l['antal']}",
                        "Etikett": STATUS_ETIKETT.get(l["status"], TOLKAD), "Metod": l["metod"]})
        for gid in self.i_index.get(i, []):
            g = next(x for x in self.globala if x["id"] == gid)
            et = FRAN_EXPORT if g["källa"] == "Fil 5" else (TOLKAD if str(g["källa"]).startswith("Fil") or g["källa"] == "SP500" else EXTERN)
            rad.append({"Var": f"Globala index: {g['namn']}", "Typ": "Indexkoppling", "Position": f"{len(g['träffar'])} träffar",
                        "Etikett": et, "Metod": f"{g['källa']} · {g['metod']}"})
        if i in self.fil10_utan:
            rad.append({"Var": "Fil 10: svenska utan delmarknad", "Typ": "Restgrupp", "Position": "–", "Etikett": FRAN_EXPORT,
                        "Metod": "Svensk symbol i fil 10 som inte placerats i Spotlight, NGM eller Nordic SME"})
        if i in self.i_bild:
            rad.append({"Var": "Bildserie", "Typ": "Referens", "Position": f"Nr {self.i_bild[i]}", "Etikett": EXTERN,
                        "Metod": "Matchad från de överlappande skärmbilderna"})
        if any(g["id"] == i for g in self.globala):
            rad.append({"Var": "Globala index (instrumentet självt)", "Typ": "Index", "Position": "–", "Etikett": FRAN_EXPORT,
                        "Metod": "Rad i fil 0"})
        return pd.DataFrame(rad)

    def lista_symboler(self, namn, endast_aktier=True):
        """Symboler (Yahoo-notation) i en börslista, export eller indexkoppling – i listans ordning."""
        if namn in self.borslistor:
            ids = self.borslistor[namn].get("id") or []
        elif namn.startswith("Fil "):
            ids = self.exporter[int(namn.split()[1].rstrip(":"))]["id_i_filordning"]
        elif namn.startswith("Index: "):
            g = next(x for x in self.globala if x["namn"] == namn[7:])
            ids = g.get("träffar") or []
        else:
            return {}
        t = self.tab.loc[[i for i in ids if i in self.tab.index]]
        if endast_aktier:
            t = t[t["ar_aktie"]]
        t = t[t["yahoo"].notna()]
        return dict(zip(t["yahoo"], t["namn"]))

    def screeninglistor(self):
        ut = list(self.borslistor)
        ut += [f"Index: {g['namn']}" for g in self.globala if g.get("träffar")]
        ut += [f"Fil {e['nr']}: {e['rubrik']}" for e in self.exporter if e["nr"] in (2, 3, 4, 10)]
        return ut

    def instrument_av_typ(self, typer):
        t = self.tab[self.tab["typ_förslag"].isin(set(typer)) & self.tab["yahoo"].notna()]
        return dict(zip(t["yahoo"], t["namn"]))

    def globala_med_symbol(self):
        return {YAHOO.get(g["symbol"], g["symbol"]): g["namn"] for g in self.globala if g.get("symbol")}

    # ---------- Kontroller ----------
    def saknade(self):
        t = self.tab
        ut = {}
        ut["Utan symbol"] = t[t["symbol"].isna()][["id", "namn", "isin", "typ_förslag"]]
        ut["Utan ISIN"] = t[t["isin"].isna()][["id", "namn", "symbol", "typ_förslag"]]
        ut["Globala index utan underlag"] = pd.DataFrame([{"Nr": n, "id": g["id"], "Namn": g["namn"], "Symbol": g["symbol"],
                                                           "Status": "Underlag saknas", "Metod": g["metod"]}
                                                          for n, g in enumerate(self.globala, 1) if g.get("träffar") is None])
        ut["Fil 10: svenska utan delmarknad"] = t.loc[[i for i in self.fil10_utan if i in t.index]][["id", "namn", "symbol", "isin"]]
        ut["Sektorvärden utanför menyn"] = pd.DataFrame(self.omatchade_sektorer, columns=["id", "Grupp", "Värde"])
        refs = set()
        for e in self.exporter:
            refs |= set(e["id_i_filordning"])
        for l in self.borslistor.values():
            refs |= set(l.get("id") or [])
        for g in self.globala:
            refs |= set(g.get("träffar") or []) | {g["id"]}
        refs |= set(self.fil10_utan) | {b["id"] for b in self.bildserie}
        ut["Refererade id som saknas"] = pd.DataFrame({"id": sorted(refs - set(t.index))})
        return ut

    def kontroller(self):
        t, k = self.tab, self.d.get("kontroll", {})
        L = {n: set(l.get("id") or []) for n, l in self.borslistor.items()}
        res = []
        def chk(namn, varde, mal):
            res.append({"Kontroll": namn, "Värde": varde, "Förväntat": mal, "OK": varde == mal})
        chk("Antal exporter", len(self.exporter), 11)
        chk("Källrader (summa av exporterna)", sum(len(e["id_i_filordning"]) for e in self.exporter), 16873)
        chk("Unika poster", len(t), 5404)
        chk("Unika id (inga dubbletter)", t["id"].nunique(), 5404)
        chk("Med symbol", int(t["symbol"].notna().sum()), 5347)
        chk("Utan symbol", int(t["symbol"].isna().sum()), 57)
        chk("Med giltigt ISIN (kontrollsiffra)", int(t["isin"].map(isin_giltig).sum()), 4915)
        chk("Troliga aktier (arbetsklassificering)", int(t["ar_aktie"].sum()), 4866)
        chk("Refererade id som saknas", len(self.saknade()["Refererade id som saknas"]), 0)
        for e in self.exporter:
            chk(f"Fil {e['nr']} ({e['rubrik']}) antal rader", len(e["id_i_filordning"]), e["antal"])
        chk("Large + Mid + Small = OMXSPI (samma aktier)", (L["Large Cap"] | L["Mid Cap"] | L["Small Cap"]) == L["OMXSPI"], True)
        chk("OMXSPI antal", len(L["OMXSPI"]), 410)
        chk("Storlekslistorna överlappar inte", len(L["Large Cap"] & L["Mid Cap"]) + len(L["Large Cap"] & L["Small Cap"]) +
            len(L["Mid Cap"] & L["Small Cap"]), 0)
        chk("Large Cap", len(L["Large Cap"]), 165)
        chk("Mid Cap", len(L["Mid Cap"]), 140)
        chk("Small Cap", len(L["Small Cap"]), 105)
        chk("Large + Mid (filter, union)", len(self.filtrera(borslista=["Listor Sverige / Large Cap", "Listor Sverige / Mid Cap"])), 305)
        chk("First North", len(L["First North"]), 327)
        chk("Fil 10 = S&P 500 + .HE + .CO + .OL + .ST", len(L["S&P 500"]) + len(L["OMXHPI"]) + len(L["OMXCPI"]) + len(L["OSEAX"]) +
            sum(1 for i in self.exporter[10]["id_i_filordning"] if str(t.at[i, "symbol"] or "").endswith(".ST")), 1141)
        chk("Fil 10 svenska (.ST)", sum(1 for i in self.exporter[10]["id_i_filordning"] if str(t.at[i, "symbol"] or "").endswith(".ST")), 242)
        chk("Fil 10 svenska utan delmarknad", len(self.fil10_utan), 65)
        def finns(sym, listor):
            ids = t.index[t["symbol"] == sym]
            return bool(len(ids)) and all(any(i in L[l] for i in ids) for l in listor)
        chk("Sectra B (SECT-B.ST) i OMXSPI och Large Cap", finns("SECT-B.ST", ["OMXSPI", "Large Cap"]), True)
        chk("Ratos B (RATO-B.ST) i OMXSPI och Mid Cap", finns("RATO-B.ST", ["OMXSPI", "Mid Cap"]), True)
        chk("Kesko Oyj A (KESKOA.HE) i det finska urvalet (OMXHPI)", finns("KESKOA.HE", ["OMXHPI"]), True)
        chk("Ratos A och Ratos B är separata poster", int(t["symbol"].isin(["RATO-A.ST", "RATO-B.ST"]).sum()), 2)
        chk("OMXSPI exkl. Large Cap (filter + Exkludera)", len(self.filtrera(borslista=["Listor Sverige / OMXSPI"],
                                                                              exkludera=["Listor Sverige / Large Cap"])), 245)
        chk("Globala index: antal rader", len(self.globala), 47)
        chk("Bildserie: antal", len(self.bildserie), 46)
        chk("Bildserie i Globala index", sum(1 for b in self.bildserie if b["id"] in {g["id"] for g in self.globala}), 5)
        chk("Tomt filter visar alla", len(self.filtrera()), 5404)
        return pd.DataFrame(res)


def isin_giltig(s):
    if not isinstance(s, str) or not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", s):
        return False
    siffror = "".join(str(int(c, 36)) for c in s[:-1])
    tot = 0
    for i, ch in enumerate(reversed(siffror)):
        n = int(ch) * (2 if i % 2 == 0 else 1)
        tot += n // 10 + n % 10
    return (10 - tot % 10) % 10 == int(s[-1])


_REG = None


def register():
    """Laddar registret en gång per process. Returnerar None om datafilen saknas."""
    global _REG
    if _REG is None:
        try:
            _REG = Register()
        except FileNotFoundError:
            return None
    return _REG
