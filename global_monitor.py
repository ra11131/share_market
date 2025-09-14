import yfinance as yf
from datetime import datetime
from typing import Dict

from config import GLOBAL_INDEX_TICKERS

class GlobalMonitor:
	def _fallback_idx(self, sym: str) -> Dict:
		try:
			df = yf.Ticker(sym).history(period='5d', interval='1d')
			if df.empty:
				return {}
			last = df.iloc[-1]
			prev = df.iloc[-2] if len(df) > 1 else None
			price = float(last['Close'])
			prev_close = float(prev['Close']) if prev is not None else float(last['Open'])
			return {'current_price': price, 'previous_close': prev_close}
		except Exception:
			return {}

	def get_global_indices(self) -> Dict[str, Dict]:
		out = {}
		for sym, name in GLOBAL_INDEX_TICKERS.items():
			try:
				t = yf.Ticker(sym)
				fi = getattr(t, 'fast_info', None)
				price = getattr(fi, 'last_price', None) if fi else None
				prev = getattr(fi, 'previous_close', None) if fi else None
				if price is None or prev is None:
					fb = self._fallback_idx(sym)
					price = fb.get('current_price')
					prev = fb.get('previous_close')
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

	def get_usdinr(self) -> Dict:
		sym = 'USDINR=X'
		try:
			t = yf.Ticker(sym)
			fi = getattr(t, 'fast_info', None)
			price = getattr(fi, 'last_price', None) if fi else None
			prev = getattr(fi, 'previous_close', None) if fi else None
			if price is None or prev is None:
				fb = self._fallback_idx(sym)
				price = fb.get('current_price')
				prev = fb.get('previous_close')
			return {
				'name': 'USD/INR',
				'symbol': sym,
				'current_price': price or 0,
				'change_percent': (((price - prev) / prev) * 100) if (price and prev) else 0,
				'timestamp': datetime.now(),
			}
		except Exception:
			return {'name': 'USD/INR', 'symbol': sym}

	def get_fii_flows_placeholder(self) -> Dict:
		# Placeholder: replace with NSE/BSE/FPI API or scraping later
		return {
			'date': datetime.now().date().isoformat(),
			'fii_net_buy_cr': None,
			'dii_net_buy_cr': None,
			'note': 'Integrate official FPI/FII flow API for live numbers'
		} 