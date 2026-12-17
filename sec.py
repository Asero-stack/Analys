"""Lång rapporthistorik för amerikanska bolag från SEC EDGAR (gratis, 10+ år per kvartal).

Bygger tabeller i samma format som yfinance (rader = poster, kolumner = periodslut) så att
resten av appen kan använda dem direkt. Kvartal som bara finns som hittills-i-år-siffror
(t.ex. kassaflöde i 10-Q) och fjärde kvartalet räknas fram ur skillnaden.
"""
import json
import urllib.request

import numpy as np
import pandas as pd

UA = "ProInvesting privat analysverktyg (kontakt: proinvesting.app@gmail.com)"

# yfinance-radnamn: lista av us-gaap-begrepp i prioritetsordning
FLODEN = {
    "Total Revenue": ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet",
                      "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueGoodsNet"],
    "Gross Profit": ["GrossProfit"],
    "EBIT": ["OperatingIncomeLoss"],
    "Net Income": ["NetIncomeLoss", "ProfitLoss"],
    "Pretax Income": ["IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
                      "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments"],
    "Tax Provision": ["IncomeTaxExpenseBenefit"],
    "Interest Expense": ["InterestExpense", "InterestExpenseNonoperating"],
    "Depreciation And Amortization": ["DepreciationDepletionAndAmortization", "DepreciationAndAmortization", "Depreciation"],
    "Operating Cash Flow": ["NetCashProvidedByUsedInOperatingActivities"],
    "Capital Expenditure": ["PaymentsToAcquirePropertyPlantAndEquipment"],
    "Cash Dividends Paid": ["PaymentsOfDividendsCommonStock", "PaymentsOfDividends"],
    "Repurchase Of Capital Stock": ["PaymentsForRepurchaseOfCommonStock"],
}
PER_AKTIE = {"Diluted EPS": ["EarningsPerShareDiluted", "EarningsPerShareBasic"]}
ANTAL = {"Diluted Average Shares": ["WeightedAverageNumberOfDilutedSharesOutstanding"]}
BALANS = {
    "Total Assets": ["Assets"],
    "Current Assets": ["AssetsCurrent"],
    "Current Liabilities": ["LiabilitiesCurrent"],
    "Stockholders Equity": ["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"],
    "Cash Cash Equivalents And Short Term Investments": ["CashAndCashEquivalentsAtCarryingValue",
                                                         "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"],
    "Inventory": ["InventoryNet"],
    "Accounts Receivable": ["AccountsReceivableNetCurrent"],
    "Retained Earnings": ["RetainedEarningsAccumulatedDeficit"],
    "Total Liabilities Net Minority Interest": ["Liabilities"],
    "Net PPE": ["PropertyPlantAndEquipmentNet"],
    "_ltdebt": ["LongTermDebtNoncurrent", "LongTermDebt"],
    "_stdebt": ["LongTermDebtCurrent", "DebtCurrent", "ShortTermBorrowings"],
}
NEGATIVA = {"Capital Expenditure", "Cash Dividends Paid", "Repurchase Of Capital Stock"}  # yfinance visar utbetalningar som negativa


def _hamta_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "identity"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def cik_for(ticker: str, karta: dict | None = None):
    karta = karta or _hamta_json("https://www.sec.gov/files/company_tickers.json")
    t = ticker.upper().replace(".", "-")
    for v in karta.values():
        if str(v.get("ticker", "")).upper() == t:
            return int(v["cik_str"])
    return None


def _fakta(facts: dict, begrepp: list, enhet: str):
    gaap = facts.get("facts", {}).get("us-gaap", {})
    for b in begrepp:
        if b in gaap:
            units = gaap[b].get("units", {})
            for u, rader in units.items():
                if u == enhet or (enhet == "USD/shares" and "/shares" in u) or (enhet == "USD" and u in ("USD",)) or \
                        (enhet == "shares" and u == "shares"):
                    df = pd.DataFrame(rader)
                    if df.empty:
                        continue
                    df = df[df["form"].astype(str).str.match(r"^(10-K|10-Q|20-F|40-F)")]
                    if not df.empty:
                        return df
    return pd.DataFrame()


def _kvartal_och_ar(df: pd.DataFrame):
    """Från perioder med start/slut: (kvartalsvärden, helårsvärden), indexerade på periodens slut."""
    if df.empty or "start" not in df.columns:
        return pd.Series(dtype=float), pd.Series(dtype=float)
    df = df.copy()
    df["start"], df["end"] = pd.to_datetime(df["start"]), pd.to_datetime(df["end"])
    df["dagar"] = (df["end"] - df["start"]).dt.days
    df = df.sort_values("filed").drop_duplicates(["start", "end"], keep="last")
    v = {(r.start, r.end): float(r.val) for r in df.itertuples()}
    kv, ar = {}, {}
    for (s, e), val in v.items():
        dagar = (e - s).days
        if 80 <= dagar <= 100:
            kv.setdefault(e, val)
        elif 350 <= dagar <= 380:
            ar[e] = val
    # Hittills-i-år: kvartal = skillnaden mellan två perioder med samma start
    for (s, e), val in v.items():
        dagar = (e - s).days
        if dagar < 150 or e in kv:
            continue
        for (s2, e2), val2 in v.items():
            if s2 == s and 80 <= (e - e2).days <= 100 and (e2 - s2).days >= 80:
                kv[e] = val - val2
                break
    # Fjärde kvartalet = helår minus årets tre första kvartal (t.ex. vinst per aktie)
    for (s, e), val in v.items():
        if 350 <= (e - s).days <= 380 and e not in kv:
            tre = [x for k, x in kv.items() if s < k < e]
            if len(tre) == 3:
                kv[e] = val - sum(tre)
    return pd.Series(kv).sort_index(), pd.Series(ar).sort_index()


def _ogonblick(df: pd.DataFrame):
    if df.empty:
        return pd.Series(dtype=float)
    df = df.copy()
    df["end"] = pd.to_datetime(df["end"])
    df = df.sort_values("filed").drop_duplicates("end", keep="last")
    return pd.Series(df["val"].astype(float).values, index=df["end"]).sort_index()


def tabeller(facts: dict, max_ar: int = 12) -> dict:
    """Returnerar {'iq','ia','cq','ca','bq','ba'} i yfinance-format."""
    gr = pd.Timestamp.now() - pd.DateOffset(years=max_ar)
    q_rader, a_rader = {}, {}
    for namn, begrepp in {**FLODEN, **PER_AKTIE, **ANTAL}.items():
        enhet = "USD/shares" if namn in PER_AKTIE else ("shares" if namn in ANTAL else "USD")
        kv, ar = _kvartal_och_ar(_fakta(facts, begrepp, enhet))
        if namn in ANTAL:  # genomsnittligt antal aktier summeras inte
            df = _fakta(facts, begrepp, enhet)
            if not df.empty:
                df = df.copy()
                df["start"], df["end"] = pd.to_datetime(df["start"]), pd.to_datetime(df["end"])
                dg = (df["end"] - df["start"]).dt.days
                kv = df[(dg >= 80) & (dg <= 100)].drop_duplicates("end", keep="last").set_index("end")["val"].astype(float).sort_index()
                ar = df[(dg >= 350) & (dg <= 380)].drop_duplicates("end", keep="last").set_index("end")["val"].astype(float).sort_index()
        if namn in NEGATIVA:
            kv, ar = -kv.abs(), -ar.abs()
        q_rader[namn], a_rader[namn] = kv, ar
    iq = pd.DataFrame(q_rader).T
    ia = pd.DataFrame(a_rader).T
    for t in (iq, ia):
        if "Operating Cash Flow" in t.index and "Capital Expenditure" in t.index:
            t.loc["Free Cash Flow"] = t.loc["Operating Cash Flow"] + t.loc["Capital Expenditure"]
        if "EBIT" in t.index and "Depreciation And Amortization" in t.index:
            t.loc["EBITDA"] = t.loc["EBIT"] + t.loc["Depreciation And Amortization"]
    b = {namn: _ogonblick(_fakta(facts, begrepp, "USD")) for namn, begrepp in BALANS.items()}
    bal = pd.DataFrame(b)
    if "_ltdebt" in bal or "_stdebt" in bal:
        bal["Total Debt"] = bal.get("_ltdebt", 0).fillna(0) + bal.get("_stdebt", 0).fillna(0) \
            if "_stdebt" in bal and "_ltdebt" in bal else bal.get("_ltdebt", bal.get("_stdebt"))
    bal = bal.drop(columns=[c for c in ("_ltdebt", "_stdebt") if c in bal])
    bq = bal.T
    ar_slut = set(ia.columns) if not ia.empty else set()
    ba = bq[[c for c in bq.columns if c in ar_slut]] if ar_slut else pd.DataFrame()

    def klipp(t):
        if t.empty:
            return t
        t = t[[c for c in t.columns if pd.Timestamp(c) >= gr]]
        return t[sorted(t.columns, reverse=True)]
    kf = ["Operating Cash Flow", "Capital Expenditure", "Free Cash Flow", "Cash Dividends Paid", "Repurchase Of Capital Stock",
          "Depreciation And Amortization"]
    ut = {}
    for namn, t in (("iq", iq), ("ia", ia)):
        t = klipp(t)
        ut[namn] = t.drop(index=[r for r in kf if r in t.index and r != "Depreciation And Amortization"])
        ut["c" + namn[1]] = t.loc[[r for r in kf if r in t.index]]
    ut["bq"], ut["ba"] = klipp(bq), klipp(ba)
    return ut


def sla_ihop(yf_df: pd.DataFrame, sec_df: pd.DataFrame) -> pd.DataFrame:
    """Yahoos siffror gäller där de finns; SEC fyller på med äldre perioder och saknade poster."""
    if sec_df is None or sec_df.empty:
        return yf_df
    if yf_df is None or yf_df.empty:
        return sec_df
    y = yf_df.copy()
    y.columns = pd.DatetimeIndex(y.columns).tz_localize(None).normalize() if getattr(pd.DatetimeIndex(y.columns), "tz", None) \
        else pd.DatetimeIndex(y.columns).normalize()
    s = sec_df.copy()
    s.columns = pd.DatetimeIndex(s.columns).normalize()
    # Matcha SEC-kolumner mot Yahoos med några dagars avvikelse
    karta = {}
    for c in s.columns:
        nara = [yc for yc in y.columns if abs((yc - c).days) <= 7]
        karta[c] = nara[0] if nara else c
    s.columns = [karta[c] for c in s.columns]
    s = s.T.groupby(level=0).last().T
    ut = y.combine_first(s)
    return ut[sorted(ut.columns, reverse=True)]


def hamta(ticker: str) -> dict | None:
    """Hämtar och bygger tabellerna. None om bolaget inte finns hos SEC eller något går fel."""
    try:
        cik = cik_for(ticker)
        if not cik:
            return None
        facts = _hamta_json(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json")
        return tabeller(facts)
    except Exception:
        return None
