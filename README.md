# 🇮🇳 India Equity AI Agent

AI-powered dashboard for Indian equities with global context, technical signals, basic fundamentals, screening, and USD/INR monitoring.

## Features
- NSE/BSE symbol support (use `.NS`/`.BO` or plain like `RELIANCE` auto-append `.NS`)
- Price, market cap, P/E, dividend yield, business summary
- Technical indicators (RSI, MACD, Bollinger, MAs, ATR)
- Screener for quick Buy/Sell ideas
- Global indices overview (S&P 500, NASDAQ, FTSE, Nikkei)
- USD/INR rate
- Streamlit dashboard

## Quickstart
```bash
pip install -r requirements.txt
streamlit run app_india.py
```

## Notes
- Data from Yahoo Finance; may have delays or gaps
- FII/DII flows placeholder included; integrate official API as needed
- Educational use only; not financial advice 