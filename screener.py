import pandas as pd
from typing import List, Dict
from india_data_retriever import IndiaDataRetriever
from ta_engine import TAEngine

class Screener:
	def __init__(self):
		self.data = IndiaDataRetriever()
		self.ta = TAEngine()

	def _composite_score(self, hist: pd.DataFrame, sig: Dict) -> float:
		if hist is None or hist.empty:
			return 0.0
		last = hist.iloc[-1]
		score = float(sig.get('strength', 0))
		# Price vs MAs
		if 'MA_50' in hist.columns and pd.notna(last['MA_50']):
			score += 10 if last['Close'] > last['MA_50'] else -5
		if 'MA_200' in hist.columns and pd.notna(last['MA_200']):
			score += 15 if last['Close'] > last['MA_200'] else -10
		# RSI proximity to 50 (mean-reversion buffer)
		if 'RSI_14' in hist.columns and pd.notna(last['RSI_14']):
			distance = abs(50 - float(last['RSI_14']))
			score += max(0, 20 - distance) * 0.5  # up to +10
		# MACD alignment
		if 'MACD' in hist.columns and 'MACD_SIGNAL' in hist.columns:
			score += 10 if last['MACD'] > last['MACD_SIGNAL'] else -5
		return score

	def screen(self, symbols: List[str]) -> List[Dict]:
		results = []
		for sym in symbols:
			info = self.data.get_stock_info(sym)
			hist = self.data.get_historical(sym, period='6mo')
			if hist.empty:
				continue
			hist = self.ta.add_indicators(hist)
			sig = self.ta.signals(hist)
			market_cap = info.get('market_cap', 0)
			rsi = float(hist['RSI_14'].iloc[-1]) if 'RSI_14' in hist.columns else None
			score = self._composite_score(hist, sig)
			results.append({
				'symbol': info.get('symbol', sym),
				'company_name': info.get('company_name', ''),
				'market_cap': market_cap,
				'rsi': rsi,
				'signal': sig.get('signal'),
				'signal_strength': sig.get('strength', 0),
				'score': round(score, 2)
			})
		df = pd.DataFrame(results)
		if not df.empty:
			df = df.sort_values(['score', 'market_cap'], ascending=[False, False])
		return df.to_dict(orient='records') 