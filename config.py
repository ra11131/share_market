INDIA_INDEX_TICKERS = {
    '^NSEI': 'NIFTY 50',
    '^BSESN': 'SENSEX',
    '^CNXIT': 'NIFTY IT',
    '^CNXPHARMA': 'NIFTY PHARMA',
    '^CNXFIN': 'NIFTY FINANCIAL SERVICES'
}

GLOBAL_INDEX_TICKERS = {
    '^GSPC': 'S&P 500',
    '^IXIC': 'NASDAQ',
    '^FTSE': 'FTSE 100',
    '^N225': 'Nikkei 225'
}

CURRENCY_TICKERS = {
    'USDINR=X': 'USD/INR'
}

DEFAULT_NSE_SYMBOLS = [
    'RELIANCE.NS', 'TCS.NS', 'INFY.NS', 'HDFCBANK.NS', 'ICICIBANK.NS',
    'BHARTIARTL.NS', 'ITC.NS', 'LT.NS', 'HINDUNILVR.NS', 'SBIN.NS',
]

REQUEST_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.9',
}

CACHE_TIMEOUT_SECONDS = 300
FII_CACHE_TIMEOUT_SECONDS = 1800 