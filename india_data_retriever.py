import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime
from typing import Dict, List
import time
import os
import certifi

# Import SSL configuration to fix certificate issues
try:
    import ssl_config
    # Apply emergency SSL bypass for corporate environments
    ssl_config.apply_ssl_fix(emergency_bypass=True)
except ImportError:
    pass

from config import INDIA_INDEX_TICKERS, CURRENCY_TICKERS, CACHE_TIMEOUT_SECONDS
from broker_clients import get_active_broker

class IndiaDataRetriever:
	def __init__(self):
		self.cache: Dict[str, tuple] = {}
		self.cache_timeout = CACHE_TIMEOUT_SECONDS
		self.broker = get_active_broker()
		# Ensure libcurl/requests have a CA bundle
		os.environ.setdefault('SSL_CERT_FILE', certifi.where())
		os.environ.setdefault('REQUESTS_CA_BUNDLE', certifi.where())
		os.environ.setdefault('CURL_CA_BUNDLE', certifi.where())

	def _normalize_symbol(self, symbol: str) -> str:
		s = symbol.strip().upper()
		if not s.endswith('.NS') and not s.endswith('.BO') and not s.startswith('^') and not s.endswith('=X'):
			s = s + '.NS'
		return s

	def get_stock_info(self, symbol: str) -> Dict:
		sym = self._normalize_symbol(symbol)
		try:
			t = yf.Ticker(sym)
			info = getattr(t, 'info', {}) or {}
			long_name = info.get('longName') or info.get('shortName') or sym
			return {
				'symbol': sym,
				'company_name': long_name,
				'sector': info.get('sector', ''),
				'industry': info.get('industry', ''),
				'market_cap': info.get('marketCap', 0),
				'employees': info.get('fullTimeEmployees', 'N/A'),
				'headquarters': f"{info.get('city', '')}, {info.get('country', '')}".strip(', '),
				'website': info.get('website', ''),
				'business_summary': info.get('longBusinessSummary', ''),
				'beta': info.get('beta', None),
				'pe_ratio': info.get('forwardPE') or info.get('trailingPE'),
				'dividend_yield': info.get('dividendYield', 0),
			}
		except Exception as e:
			print(f"get_stock_info error for {sym}: {e}")
			return {'symbol': sym}

	def get_historical(self, symbol: str, period: str = '1y', interval: str = '1d') -> pd.DataFrame:
		sym = self._normalize_symbol(symbol)
		try:
			# Use adjusted prices for more accurate TA and returns
			df = yf.Ticker(sym).history(period=period, interval=interval, auto_adjust=True)
			if df.empty:
				return df
			# Ensure standard columns exist
			for col in ['Open','High','Low','Close']:
				if col not in df.columns:
					df[col] = np.nan
			df['Daily_Return'] = df['Close'].pct_change()
			df['Cumulative_Return'] = (1 + df['Daily_Return']).cumprod() - 1
			for w in [10, 20, 50, 200]:
				df[f'MA_{w}'] = df['Close'].rolling(w).mean()
			df['Volatility_30d'] = df['Daily_Return'].rolling(30).std() * np.sqrt(252)
			return df
		except Exception as e:
			print(f"get_historical error for {sym}: {e}")
			return pd.DataFrame()

	def _fallback_price_from_history(self, sym: str) -> Dict:
		try:
			# Try intraday first for a closer-to-live price
			intraday = yf.Ticker(sym).history(period='1d', interval='1m')
			if intraday is not None and not intraday.empty:
				last = intraday.iloc[-1]
				current = float(last['Close'])
				# Previous close from daily
				daily = yf.Ticker(sym).history(period='2d', interval='1d')
				prev = float(daily.iloc[-2]['Close']) if len(daily) > 1 else float(daily.iloc[-1]['Open'])
				return {
					'current_price': current,
					'previous_close': prev,
					'change': current - prev,
					'change_percent': ((current - prev) / prev * 100) if prev else 0,
				}
			# Fallback to last daily close
			df = yf.Ticker(sym).history(period='5d', interval='1d')
			if df.empty:
				return {}
			last = df.iloc[-1]
			prev = df.iloc[-2] if len(df) > 1 else None
			current = float(last['Close'])
			previous_close = float(prev['Close']) if prev is not None else float(last['Open'])
			return {
				'current_price': current,
				'previous_close': previous_close,
				'change': current - previous_close,
				'change_percent': ((current - previous_close) / previous_close * 100) if previous_close else 0,
			}
		except Exception:
			return {}

	def get_realtime(self, symbol: str) -> Dict:
		sym = self._normalize_symbol(symbol)
		key = f"rt_{sym}"
		now = time.time()
		if key in self.cache and now - self.cache[key][1] < self.cache_timeout:
			return self.cache[key][0]
		try:
			# Prefer broker quotes if available
			if self.broker is not None:
				bq = self.broker.get_quote(sym)
				if bq and 'current_price' in bq and 'previous_close' in bq:
					price = bq['current_price']
					prev = bq['previous_close']
					change = price - prev
					data = {
						'symbol': sym,
						'current_price': price,
						'previous_close': prev,
						'change': change,
						'change_percent': ((change / prev) * 100) if prev else 0,
						'timestamp': datetime.now(),
					}
					self.cache[key] = (data, now)
					return data
			t = yf.Ticker(sym)
			fi = getattr(t, 'fast_info', None)
			price = None
			prev = None
			if fi:
				price = getattr(fi, 'last_price', None) or getattr(fi, 'last_price', None)
				prev = getattr(fi, 'previous_close', None)
			if price is None or prev is None:
				fallback = self._fallback_price_from_history(sym)
				price = fallback.get('current_price')
				prev = fallback.get('previous_close')
			change = (price - prev) if (price is not None and prev) else 0
			data = {
				'symbol': sym,
				'current_price': price or 0,
				'previous_close': prev or 0,
				'change': change,
				'change_percent': ((change / prev) * 100) if prev else 0,
				'timestamp': datetime.now(),
			}
			self.cache[key] = (data, now)
			return data
		except Exception as e:
			print(f"get_realtime error for {sym}: {e}")
			return {'symbol': sym}

	def get_india_indices(self) -> Dict[str, Dict]:
		out = {}
		for sym, name in INDIA_INDEX_TICKERS.items():
			try:
				t = yf.Ticker(sym)
				fi = getattr(t, 'fast_info', None)
				price = getattr(fi, 'last_price', None) if fi else None
				prev = getattr(fi, 'previous_close', None) if fi else None
				if price is None or prev is None:
					fallback = self._fallback_price_from_history(sym)
					price = fallback.get('current_price')
					prev = fallback.get('previous_close')
				out[sym] = {
					'name': name,
					'symbol': sym,
					'current_price': price or 0,
					'change_percent': (((price - prev) / prev) * 100) if (price and prev) else 0,
					'timestamp': datetime.now(),
				}
			except Exception:
				out[sym] = {'name': name}
		return out

	def get_currency(self) -> Dict[str, Dict]:
		out = {}
		for sym, name in CURRENCY_TICKERS.items():
			try:
				t = yf.Ticker(sym)
				fi = getattr(t, 'fast_info', None)
				price = getattr(fi, 'last_price', None) if fi else None
				prev = getattr(fi, 'previous_close', None) if fi else None
				if price is None or prev is None:
					fallback = self._fallback_price_from_history(sym)
					price = fallback.get('current_price')
					prev = fallback.get('previous_close')
				out[sym] = {
					'name': name,
					'symbol': sym,
					'current_price': price or 0,
					'change_percent': (((price - prev) / prev) * 100) if (price and prev) else 0,
					'timestamp': datetime.now(),
				}
			except Exception:
				out[sym] = {'name': name}
		return out 