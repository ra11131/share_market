## India Equity AI Agent – Functionality Overview

### Purpose
- Educational Streamlit app for exploring Indian equities with market data, technical analysis, simple screening, and global context.

### High-Level Features
- Streamlit UI with tabs: Overview, Global & Macro, Screener, Analyze Stocks, Alerts.
- Real-time/near-real-time prices via yfinance and optional broker API.
- Technical indicators (RSI, EMA, MACD, Bollinger, ATR) and basic Buy/Sell/Hold signals.
- Screener scoring and ranked Buy/Sell candidates with CSV export.
- SSL reliability for corporate networks (automatic fixes with optional emergency bypass).

### Modules & Responsibilities

#### app_india.py (Streamlit UI)
- Sets page config and initializes services: `IndiaDataRetriever`, `GlobalMonitor`, `TAEngine`, `Screener`.
- Sidebar controls:
  - Symbols input (comma-separated), historical period, toggle technical indicators, screener enablement.
  - Display toggles for Overview and Global sections.
- Tabs:
  - Overview:
    - Market snapshot metrics for key Indian indices (NIFTY, SENSEX, etc.).
    - Sector performance (Avg 1M %) computed from historical returns.
    - Today’s Recommendations: uses `Screener` to list Buy/Sell candidates; if no explicit Buy/Sell, falls back to top/bottom by overall score. Provides CSV download of full screener output.
  - Global & Macro:
    - Global indices (S&P 500, NASDAQ, FTSE, Nikkei) with price and daily change.
    - USD/INR metric.
    - Placeholder for FII/DII flows (JSON stub).
  - Screener:
    - Displays the full screener table for selected symbols.
  - Analyze Stocks:
    - For each selected symbol (top N), shows company info, real-time metrics, market cap in crore, and a table enriched with indicators if enabled.
  - Alerts:
    - Based on RSI thresholds and moving average crossovers derived from recent candles.
- SSL integration: imports `ssl_config` and applies emergency bypass for corporate environments to avoid TLS errors.

#### india_data_retriever.py (Data Retrieval)
- Symbol normalization to NSE suffix when needed (adds `.NS` unless `.BO`, `^index`, or `=X`).
- Caching: in-memory cache with TTL from `config.CACHE_TIMEOUT_SECONDS` for real-time calls.
- Methods:
  - `get_stock_info(symbol)`: Company name, sector, industry, market cap, basic fundamentals from yfinance.
  - `get_historical(symbol, period='1y', interval='1d')`:
    - Fetches adjusted OHLCV via yfinance.
    - Ensures core columns exist; computes daily and cumulative returns.
    - Adds moving averages (MA 10/20/50/200) and 30d volatility.
  - `get_realtime(symbol)`:
    - Prefers broker quotes (if configured). Otherwise tries `fast_info` and falls back to recent history.
    - Returns current price, previous close, absolute and percentage change.
  - `get_india_indices()` and `get_currency()` for indices and USD/INR using similar logic with safe fallbacks.
- SSL environment setup at init; integrates with `ssl_config` to ensure requests succeed behind proxies.

#### ta_engine.py (Technical Analysis)
- `add_indicators(df)`:
  - RSI(14), EMA(12/26), MACD and MACD signal, Bollinger Bands, ATR(14).
  - Forward-fills indicator series for cleaner charts.
- `signals(df)`:
  - Simple rule-based Buy/Sell/Hold with a numeric strength score based on RSI, MACD relation, and Bollinger extremes.

#### screener.py (Stock Screener)
- For each symbol:
  - Fetches info and 6-month history, enriches with indicators.
  - Computes a composite score:
    - Price above/below MA50/MA200.
    - RSI distance from 50 (mean-reversion buffer).
    - MACD alignment.
  - Produces rows with: `symbol`, `company_name`, `market_cap`, `rsi`, `signal`, `signal_strength`, `score`.
- Results are sorted by `score` then `market_cap` (descending) for ranking.
- UI shows Buy/Sell subsets; if none, UI falls back to top/bottom by score.

#### global_monitor.py (Global Markets)
- Retrieves global indices using yfinance `fast_info` with fallback to recent history.
- Computes percentage change from previous close.
- Provides USD/INR metric similarly.

#### broker_clients.py (Optional Broker Integration)
- `ZerodhaClient` (if `kiteconnect` and credentials are present) can provide live quotes.
- `get_active_broker()` attempts Zerodha and returns a client or `None`.
- Environment variables expected:
  - `ZK_API_KEY` and `ZK_ACCESS_TOKEN` for Zerodha.

#### sentiment.py (Text Sentiment)
- Simple sentiment analysis via TextBlob combining headline and optional summary.
- Returns label (Positive/Neutral/Negative) and polarity score.

#### config.py (Configuration)
- Index symbol maps for India and Global, currency tickers.
- Default NSE symbols list.
- HTTP request headers for scraping-friendly defaults.
- Cache TTLs for data and FII placeholder.

#### ssl_config.py and sitecustomize.py (SSL Handling)
- `sitecustomize.py` runs on Python startup, setting `SSL_CERT_FILE`, `REQUESTS_CA_BUNDLE`, and `CURL_CA_BUNDLE` to a valid CA bundle.
- `ssl_config.py` provides:
  - Integration with Windows system certs via `pip-system-certs` (if available).
  - Session configuration and retry strategy for requests/yfinance.
  - Emergency bypass mode (development/corporate only) that disables certificate verification and patches `curl_cffi` usage.
- The app imports and applies SSL fixes automatically to prevent `curl: (60)` errors.

### Data Flow
- UI gathers symbol list and settings → calls `IndiaDataRetriever` for info/history/real-time → `TAEngine` computes indicators and signals → `Screener` ranks candidates → UI shows metrics, charts, tables, and alerts.

### Error Handling & Robustness
- Extensive try/except around network calls with safe fallbacks.
- Empty DataFrames handled gracefully in UI and logic.
- Caching reduces rate limits and improves responsiveness.

### Running the App
- Create venv and install:
  - `pip install -r requirements.txt`
- Start app:
  - `streamlit run app_india.py`
- If behind corporate proxy, the app auto-applies SSL fixes; for stricter networks you can export your organization’s root CA or use the emergency bypass already integrated.

### Environment Variables (Optional)
- For Zerodha integration:
  - `ZK_API_KEY`, `ZK_ACCESS_TOKEN`.
- Proxy variables if required by your network:
  - `HTTPS_PROXY`, `HTTP_PROXY`.

### Limitations & Notes
- Educational tool; not investment advice.
- yfinance data may be delayed or adjusted; use broker APIs for official real-time prices.
- Screener is rule-based and simple; scoring can be extended.
- Emergency SSL bypass reduces TLS security; enabled for corporate environments causing certificate errors.

### Future Enhancements (Ideas)
- Candlestick charts and interactive indicators in UI.
- News ingestion and sentiment integration per symbol.
- FII/DII flows from official sources.
- Portfolio backtesting and risk metrics.
- Configurable screener rules and weights via UI. 