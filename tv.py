"""TradingViews gratis interaktiva kursdiagram (med ritverktyg och indikatorer), inbäddat i appen."""
import json

import streamlit.components.v1 as components

BORS = {".ST": "OMXSTO", ".OL": "OSL", ".CO": "OMXCOP", ".HE": "OMXHEX", ".DE": "XETR", ".L": "LSE", ".PA": "EURONEXT",
        ".AS": "EURONEXT", ".TO": "TSX"}
SPECIAL = {"^OMX": "OMXSTO:OMXS30", "^GSPC": "SP:SPX", "^IXIC": "NASDAQ:IXIC", "^NDX": "NASDAQ:NDX", "^DJI": "DJ:DJI",
           "^GDAXI": "XETR:DAX", "^FTSE": "FTSE:UKX", "^VIX": "CBOE:VIX", "GC=F": "COMEX:GC1!", "SI=F": "COMEX:SI1!",
           "HG=F": "COMEX:HG1!", "CL=F": "NYMEX:CL1!", "BZ=F": "NYMEX:BB1!", "NG=F": "NYMEX:NG1!", "BTC-USD": "BITSTAMP:BTCUSD",
           "ETH-USD": "BITSTAMP:ETHUSD", "DX-Y.NYB": "TVC:DXY", "^TNX": "TVC:US10Y"}


def symbol(ticker: str) -> str:
    t = ticker.upper()
    if t in SPECIAL:
        return SPECIAL[t]
    for suf, bors in BORS.items():
        if t.endswith(suf):
            bas = t[: -len(suf)].replace("-", "_")
            return f"{bors}:{bas}"
    if t.endswith("=X"):
        return f"FX_IDC:{t[:-2]}" if len(t) > 5 else f"FX_IDC:USD{t[:-2]}"
    if t.endswith("-USD"):
        return f"CRYPTO:{t[:-4]}USD"
    return t


def diagram(ticker: str, hojd: int = 520, intervall: str = "D", sma200: bool = True):
    cfg = {"width": "100%", "height": hojd - 10, "symbol": symbol(ticker), "interval": intervall, "timezone": "Europe/Stockholm",
           "theme": "light", "style": "1", "locale": "sv_SE", "allow_symbol_change": True, "withdateranges": True,
           "hide_side_toolbar": False, "details": False, "calendar": False, "support_host": "https://www.tradingview.com"}
    if sma200:
        cfg["studies"] = [{"id": "MASimple@tv-basicstudies", "inputs": {"length": 200}}]
    html = ("<style>html,body{margin:0;padding:0;height:100%;overflow:hidden}</style>"
            f"<div class='tradingview-widget-container' style='height:{hojd - 10}px;width:100%'>"
            f"<div class='tradingview-widget-container__widget' style='height:{hojd - 10}px;width:100%'></div>"
            "<script type='text/javascript' src='https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js' async>"
            f"{json.dumps(cfg)}</script></div>")
    components.html(html, height=hojd)
