import requests
import pandas as pd
from typing import List, Dict, Tuple

from screener import Screener
from config import REQUEST_HEADERS

YF_TRENDING_IN_URL = "https://query1.finance.yahoo.com/v1/finance/trending/IN?count=50"
YF_PREDEFINED_URL = "https://query2.finance.yahoo.com/v1/finance/screener/predefined/saved"

# These scrIds are Yahoo Finance predefined screeners for India region
YF_SCR_IDS = {
    'most_actives_in': 'Most Actives (IN)',
    'day_gainers_in': 'Day Gainers (IN)',
    'day_losers_in': 'Day Losers (IN)'
}


def _normalize_symbol(symbol: str) -> str:
    s = symbol.strip().upper()
    if s.startswith('^') or s.endswith('=X'):
        return s
    if not s.endswith('.NS') and not s.endswith('.BO'):
        s = s + '.NS'
    return s


def fetch_yahoo_trending_in() -> List[str]:
    try:
        r = requests.get(YF_TRENDING_IN_URL, timeout=10, headers=REQUEST_HEADERS)
        r.raise_for_status()
        data = r.json() or {}
        lists = data.get('finance', {}).get('result', [])
        if not lists:
            return []
        symbols = []
        for item in lists[0].get('quotes', []):
            sym = item.get('symbol')
            if not sym:
                continue
            if '=' in sym or sym.startswith('^'):
                continue
            symbols.append(_normalize_symbol(sym))
        return list(dict.fromkeys(symbols))  # de-dup preserving order
    except Exception:
        return []


def fetch_yahoo_screener(scr_id: str, count: int = 50) -> List[str]:
    try:
        params = {"count": str(count), "scrIds": scr_id}
        r = requests.get(YF_PREDEFINED_URL, params=params, timeout=10, headers=REQUEST_HEADERS)
        r.raise_for_status()
        data = r.json() or {}
        results = data.get('finance', {}).get('result', [])
        if not results:
            return []
        quotes = results[0].get('quotes', [])
        out: List[str] = []
        for q in quotes:
            sym = q.get('symbol')
            if not sym:
                continue
            if '=' in sym or sym.startswith('^'):
                continue
            out.append(_normalize_symbol(sym))
        return list(dict.fromkeys(out))
    except Exception:
        return []


def get_top_apps_trending() -> Dict[str, List[str]]:
    """
    Aggregate trending stocks from multiple popular Indian finance apps via
    public Yahoo Finance proxies (approximation). Keys emulate app sources.
    """
    out: Dict[str, List[str]] = {}
    # Proxies for Zerodha/Groww/Angel/ETMoney discovery lists
    out['zerodha_trending'] = fetch_yahoo_trending_in()
    out['groww_most_actives'] = fetch_yahoo_screener('most_actives_in')
    out['angel_day_gainers'] = fetch_yahoo_screener('day_gainers_in')
    out['etmoney_popular_today'] = fetch_yahoo_screener('day_gainers_in')
    return out


def union_trending_symbols(trending: Dict[str, List[str]], limit: int = 60) -> List[str]:
    ordered: List[str] = []
    for _, lst in trending.items():
        for s in lst:
            if s not in ordered:
                ordered.append(s)
    return ordered[:limit]


def rank_trending_with_screener(symbols: List[str]) -> pd.DataFrame:
    if not symbols:
        return pd.DataFrame()
    scr = Screener()
    records = scr.screen(symbols)
    df = pd.DataFrame(records)
    if df.empty:
        return df
    # Ensure consistent types
    for col in ['score', 'signal_strength', 'market_cap']:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
    df = df.sort_values(['score', 'market_cap'], ascending=[False, False])
    return df


def best_buys_today_alert(df: pd.DataFrame, top_n: int = 5) -> Tuple[str, List[Dict]]:
    if df is None or df.empty:
        return ("No trending data available today.", [])
    buys = df[df['signal'] == 'Buy'] if 'signal' in df.columns else df
    if buys.empty:
        buys = df
    top = buys.head(top_n).copy()
    # Build short alert string
    parts: List[str] = []
    for _, row in top.iterrows():
        sym = row.get('symbol') or ''
        score = row.get('score', 0)
        parts.append(f"{sym} (score {score:.1f})")
    alert = "Best stocks to watch today: " + ", ".join(parts) if parts else "No qualifying picks today."
    return (alert, top.to_dict(orient='records')) 