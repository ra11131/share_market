import pandas as pd
import numpy as np
import ta
from typing import Dict

class TAEngine:
	def add_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
		if df is None or df.empty:
			return df
		data = df.copy()
		# Momentum
		data['RSI_14'] = ta.momentum.rsi(data['Close'], window=14)
		# EMA and MACD (use ta's macd for consistency with macd_signal)
		data['EMA_12'] = ta.trend.ema_indicator(data['Close'], window=12)
		data['EMA_26'] = ta.trend.ema_indicator(data['Close'], window=26)
		data['MACD'] = ta.trend.macd(data['Close'])
		data['MACD_SIGNAL'] = ta.trend.macd_signal(data['Close'])
		# Volatility bands and ATR
		data['BB_UPPER'] = ta.volatility.bollinger_hband(data['Close'])
		data['BB_LOWER'] = ta.volatility.bollinger_lband(data['Close'])
		# Guard ATR for short series to avoid IndexError inside ta
		try:
			if len(data) >= 14:
				data['ATR_14'] = ta.volatility.average_true_range(data['High'], data['Low'], data['Close'], window=14)
			else:
				data['ATR_14'] = np.nan
		except Exception:
			data['ATR_14'] = np.nan
		# Light NaN forward fill for plotting/signals
		data[['RSI_14','EMA_12','EMA_26','MACD','MACD_SIGNAL','BB_UPPER','BB_LOWER','ATR_14']] = (
			data[['RSI_14','EMA_12','EMA_26','MACD','MACD_SIGNAL','BB_UPPER','BB_LOWER','ATR_14']].ffill()
		)
		return data

	def signals(self, df: pd.DataFrame) -> Dict:
		if df is None or df.empty:
			return {'signal': 'Hold', 'reasons': []}
		last = df.iloc[-1]
		reasons = []
		buy = 0
		sell = 0
		# RSI
		if last.get('RSI_14', 50) < 30:
			buy += 1; reasons.append('RSI oversold')
		if last.get('RSI_14', 50) > 70:
			sell += 1; reasons.append('RSI overbought')
		# MACD
		if last.get('MACD', 0) > last.get('MACD_SIGNAL', 0):
			buy += 1; reasons.append('MACD bullish')
		else:
			sell += 1; reasons.append('MACD bearish')
		# Bollinger extremes
		price = float(last['Close'])
		upper = last.get('BB_UPPER', np.nan)
		lower = last.get('BB_LOWER', np.nan)
		if pd.notna(upper) and price > upper:
			sell += 1; reasons.append('Price above Bollinger upper')
		if pd.notna(lower) and price < lower:
			buy += 1; reasons.append('Price below Bollinger lower')
		# Decision
		if buy > sell + 1:
			return {'signal': 'Buy', 'strength': (buy - sell) * 10, 'reasons': reasons}
		if sell > buy + 1:
			return {'signal': 'Sell', 'strength': (sell - buy) * 10, 'reasons': reasons}
		return {'signal': 'Hold', 'strength': 50, 'reasons': reasons} 