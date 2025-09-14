import os
import certifi
# Ensure requests/urllib use valid CA bundle (fixes curl: (60) SSL certificate problem)
os.environ.setdefault('SSL_CERT_FILE', certifi.where())
os.environ.setdefault('REQUESTS_CA_BUNDLE', certifi.where())

# Import SSL configuration to fix certificate issues
try:
    import ssl_config
    # Apply emergency SSL bypass for corporate environments
    ssl_config.apply_ssl_fix(emergency_bypass=True)
except ImportError:
    pass

import streamlit as st
import pandas as pd
from datetime import datetime
from io import StringIO

from config import DEFAULT_NSE_SYMBOLS
from india_data_retriever import IndiaDataRetriever
from global_monitor import GlobalMonitor
from ta_engine import TAEngine
from screener import Screener
from india_app_trends import get_top_apps_trending, union_trending_symbols, rank_trending_with_screener, best_buys_today_alert
from ipo_scanner import get_ongoing_ipos_scored

st.set_page_config(page_title="India Equity AI Agent", page_icon="🇮🇳", layout="wide")

@st.cache_data(ttl=300, hash_funcs={IndiaDataRetriever: lambda _: 'idr'})
def load_history(_data: IndiaDataRetriever, symbol: str, period: str):
    return _data.get_historical(symbol, period=period)


@st.cache_data(ttl=300)
def load_apps_trending_and_ranking():
    trending = get_top_apps_trending()
    union_syms = union_trending_symbols(trending, limit=80)
    ranked_df = rank_trending_with_screener(union_syms)
    alert_text, top_rows = best_buys_today_alert(ranked_df, top_n=8)
    return trending, ranked_df, alert_text, top_rows


@st.cache_data(ttl=900)
def load_ipos():
    return get_ongoing_ipos_scored()


def compute_sector_performance(data: IndiaDataRetriever, ta: TAEngine, symbols: list, period: str):
    rows = []
    for sym in symbols[:50]:
        try:
            info = data.get_stock_info(sym)
            hist = data.get_historical(sym, period=period)
            if hist.empty or 'Close' not in hist.columns:
                continue
            last = hist.iloc[-1]
            prev = hist.iloc[-21] if len(hist) > 21 else hist.iloc[0]
            last_close = float(last.get('Close')) if pd.notna(last.get('Close')) else None
            prev_close = float(prev.get('Close')) if pd.notna(prev.get('Close')) else None
            if last_close is None or prev_close is None or prev_close <= 0:
                continue
            perf_1m = ((last_close - prev_close) / prev_close) * 100
            rows.append({
                'symbol': info.get('symbol', sym),
                'sector': info.get('sector', 'Unknown') or 'Unknown',
                'perf_1m': perf_1m
            })
        except Exception:
            continue
    df = pd.DataFrame(rows)
    if df.empty:
        return pd.DataFrame(columns=['sector', 'avg_perf_1m'])
    agg = (df.groupby('sector', as_index=False)['perf_1m']
             .mean()
             .rename(columns={'perf_1m': 'avg_perf_1m'})
             .sort_values('avg_perf_1m', ascending=False))
    return agg


def build_alerts(hist: pd.DataFrame):
    alerts = []
    if hist is None or hist.empty:
        return alerts
    last = hist.iloc[-1]
    prev = hist.iloc[-2] if len(hist) > 1 else last
    # RSI alerts
    if 'RSI_14' in hist.columns and pd.notna(last.get('RSI_14')):
        if last['RSI_14'] < 30:
            alerts.append('RSI < 30 (Oversold)')
        if last['RSI_14'] > 70:
            alerts.append('RSI > 70 (Overbought)')
    # MA cross alerts
    for w in [20, 50]:
        ma_col = f'MA_{w}'
        if ma_col in hist.columns and pd.notna(prev.get(ma_col)) and pd.notna(last.get(ma_col)):
            crossed_up = prev['Close'] < prev[ma_col] and last['Close'] >= last[ma_col]
            crossed_down = prev['Close'] > prev[ma_col] and last['Close'] <= last[ma_col]
            if crossed_up:
                alerts.append(f'Price crossed ABOVE MA{w}')
            if crossed_down:
                alerts.append(f'Price crossed BELOW MA{w}')
    return alerts


def main():
    st.title("🇮🇳 Intelligent Stock Market Agent (India)")
    st.caption("Educational tool. Not investment advice.")

    data = IndiaDataRetriever()
    gm = GlobalMonitor()
    ta = TAEngine()
    screener = Screener()

    with st.sidebar:
        st.header("Configure")
        symbols_text = st.text_area("Symbols (comma-separated)", value=",".join(DEFAULT_NSE_SYMBOLS))
        symbols = [s.strip() for s in symbols_text.split(",") if s.strip()]
        period = st.selectbox("Historical period", ['6mo', '1y', '2y', '5y'], index=1)
        show_ta = st.checkbox("Show Technical Indicators", value=True)
        run_screen = st.checkbox("Run Screener", value=True)
        st.divider()
        st.subheader("Display")
        show_overview = st.checkbox("Show Overview", value=True)
        show_global = st.checkbox("Show Global & USD/INR", value=True)

    tabs = st.tabs(["Overview", "Global & Macro", "Screener", "Analyze Stocks", "Alerts", "Apps Trends", "IPOs"])

    # Overview Tab
    with tabs[0]:
        if show_overview:
            # Best Buys Today banner (from app trends)
            try:
                _tr, _rank, alert_text, _rows = load_apps_trending_and_ranking()
                if alert_text:
                    st.success(alert_text)
            except Exception:
                pass
            st.subheader("Market Snapshot")
            ii = data.get_india_indices()
            if ii:
                cols = st.columns(len(ii))
                for i, (k, v) in enumerate(ii.items()):
                    with cols[i]:
                        if 'current_price' in v:
                            st.metric(v['name'], f"{v['current_price']}", f"{v['change_percent']:.2f}%")
                        else:
                            st.metric(v['name'], "-", "-")
            st.divider()
            st.subheader("Top Sectors (Avg 1M %)")
            sector_df = compute_sector_performance(data, ta, symbols, period='6mo')
            if not sector_df.empty:
                st.bar_chart(sector_df.set_index('sector')['avg_perf_1m'])
            else:
                st.info("Sector performance unavailable for the chosen symbols.")
            st.divider()
            st.subheader("Today’s Recommendations")
            ideas = screener.screen(symbols) if run_screen else []
            if ideas:
                df_ideas = pd.DataFrame(ideas)
                # Fill missing values for display clarity
                df_ideas = df_ideas.fillna({
                    'company_name': '',
                    'score': 0,
                    'signal_strength': 0,
                    'market_cap': 0,
                    'rsi': 0,
                })
                # Calculate Buy/Sell subsets
                buys = df_ideas[df_ideas['signal'] == 'Buy'].head(10)
                sells = df_ideas[df_ideas['signal'] == 'Sell'].head(10)
                # Fallbacks if no explicit Buy/Sell signals present
                if buys.empty:
                    buys = (df_ideas.sort_values(['score', 'market_cap'], ascending=[False, False])
                                     .head(10))
                if sells.empty:
                    sells = (df_ideas.sort_values(['score', 'market_cap'], ascending=[True, True])
                                      .head(10))
                c1, c2 = st.columns(2)
                with c1:
                    st.write("Buy Candidates")
                    st.dataframe(buys[['symbol', 'company_name', 'score', 'signal_strength', 'market_cap', 'rsi']], use_container_width=True)
                with c2:
                    st.write("Sell Candidates")
                    st.dataframe(sells[['symbol', 'company_name', 'score', 'signal_strength', 'market_cap', 'rsi']], use_container_width=True)
                # Download
                csv = df_ideas.to_csv(index=False)
                st.download_button("Download Screener CSV", csv, file_name=f"screener_{datetime.now().date()}.csv", mime='text/csv')
            else:
                st.info("No ideas from screener.")

    # Global & Macro Tab
    with tabs[1]:
        if show_global:
            st.subheader("Global Indices")
            gi = gm.get_global_indices()
            if gi:
                cols = st.columns(len(gi))
                for i, (k, v) in enumerate(gi.items()):
                    with cols[i]:
                        if 'current_price' in v:
                            st.metric(v['name'], f"{v['current_price']}", f"{v['change_percent']:.2f}%")
                        else:
                            st.metric(v['name'], "-", "-")
            st.subheader("USD/INR")
            usdinr = gm.get_usdinr()
            if 'current_price' in usdinr:
                st.metric(usdinr['name'], f"{usdinr['current_price']}", f"{usdinr['change_percent']:.2f}%")
            else:
                st.metric("USD/INR", "-", "-")
            st.subheader("FII / DII Flows (Placeholder)")
            fii = gm.get_fii_flows_placeholder()
            st.json(fii)

    # Screener Tab
    with tabs[2]:
        st.subheader("Screener")
        if run_screen and symbols:
            ideas = screener.screen(symbols)
            if ideas:
                df_ideas = pd.DataFrame(ideas)
                st.dataframe(df_ideas, use_container_width=True)
            else:
                st.info("No screen results.")
        else:
            st.info("Enable screener in the sidebar and provide symbols.")

    # Analyze Stocks Tab
    with tabs[3]:
        st.subheader("Analyze Stocks")
        for sym in symbols[:8]:
            info = data.get_stock_info(sym)
            hist = load_history(data, sym, period)
            if hist.empty:
                continue
            hist = ta.add_indicators(hist) if show_ta else hist
            rt = data.get_realtime(sym)

            st.markdown(f"### {info.get('company_name', sym)} ({info.get('symbol', sym)})")
            c1, c2, c3, c4 = st.columns(4)
            with c1:
                if rt:
                    st.metric("Price", f"{rt.get('current_price', 0):.2f}", f"{rt.get('change_percent', 0):.2f}%")
            with c2:
                mc = info.get('market_cap') or 0
                st.metric("Market Cap", f"₹{mc/1e7:.1f} Cr")
            with c3:
                st.metric("P/E", f"{info.get('pe_ratio', 0) if info.get('pe_ratio') else '-'}")
            with c4:
                st.metric("Dividend Yield", f"{(info.get('dividend_yield',0) or 0)*100:.2f}%")

            # Price chart
            st.line_chart(hist[['Close']])
            if show_ta:
                ta_cols = [c for c in ['MA_20','MA_50','RSI_14'] if c in hist.columns]
                if ta_cols:
                    st.area_chart(hist[ta_cols])

            sig = TAEngine().signals(hist if show_ta else hist)
            with st.expander("Signals and Summary", expanded=False):
                st.write(f"Signal: {sig.get('signal')} (strength: {sig.get('strength',0)})")
                if sig.get('reasons'):
                    st.write("Reasons:")
                    for r in sig['reasons'][:5]:
                        st.write(f"- {r}")

            with st.expander("Company Overview", expanded=False):
                st.write(info.get('business_summary','Not available')[:800])

            st.divider()

    # Alerts Tab
    with tabs[4]:
        st.subheader("Live Alerts (session-only)")
        if not symbols:
            st.info("Provide symbols in the sidebar.")
        else:
            for sym in symbols[:20]:
                hist = load_history(data, sym, period)
                hist = ta.add_indicators(hist) if show_ta and not hist.empty else hist
                av = build_alerts(hist)
                if av:
                    st.write(f"{sym}: ")
                    for a in av:
                        st.write(f"- {a}")

    # Apps Trends Tab
    with tabs[5]:
        st.subheader("Top Indian Apps Trends + Best Buys Today")
        trending, ranked_df, alert_text, top_rows = load_apps_trending_and_ranking()
        if not any(trending.values()):
            st.info("Could not fetch trending lists right now.")
        else:
            c1, c2 = st.columns(2)
            with c1:
                st.write("Trending Sources")
                st.json({k: v[:15] for k, v in trending.items()})
            with c2:
                st.success(alert_text)
            if not ranked_df.empty:
                st.dataframe(ranked_df[['symbol','company_name','score','signal','signal_strength','market_cap','rsi']], use_container_width=True)
            else:
                st.info("No ranked results.")

    # IPOs Tab
    with tabs[6]:
        st.subheader("Ongoing IPOs and Recommendations")
        try:
            ipos = load_ipos()
        except Exception:
            ipos = []
        if not ipos:
            st.info("No IPOs found right now or failed to fetch.")
        else:
            df_ipos = pd.DataFrame(ipos)
            # Display key columns
            show_cols = [
                'name','open','close','price_band','lot_size','issue_size_cr',
                'last_year_revenue_cr','last_year_pat_cr','score','recommendation','detail_url'
            ]
            show_cols = [c for c in show_cols if c in df_ipos.columns]
            st.dataframe(df_ipos[show_cols], use_container_width=True)
            # Download
            csv = df_ipos.to_csv(index=False)
            st.download_button("Download IPOs CSV", csv, file_name=f"ipos_{datetime.now().date()}.csv", mime='text/csv')


if __name__ == '__main__':
    main() 