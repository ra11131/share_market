import os
from typing import Optional, Dict

class BaseBrokerClient:
    def get_quote(self, symbol: str) -> Optional[Dict]:
        raise NotImplementedError

class ZerodhaClient(BaseBrokerClient):
    def __init__(self):
        try:
            from kiteconnect import KiteConnect
        except Exception as e:
            raise ImportError("kiteconnect not installed")
        api_key = os.getenv("ZK_API_KEY")
        access_token = os.getenv("ZK_ACCESS_TOKEN")
        if not api_key or not access_token:
            raise RuntimeError("Zerodha credentials not provided")
        self.kite = KiteConnect(api_key=api_key)
        self.kite.set_access_token(access_token)

    def _to_kite_symbol(self, symbol: str) -> str:
        # Convert RELIANCE.NS -> NSE:RELIANCE
        s = symbol.upper().replace(".NS", "").replace(".BO", "")
        return f"NSE:{s}"

    def get_quote(self, symbol: str) -> Optional[Dict]:
        try:
            kite_sym = self._to_kite_symbol(symbol)
            q = self.kite.quote([kite_sym])
            data = q.get(kite_sym) or {}
            last = data.get('last_price')
            prev = data.get('ohlc', {}).get('close')
            if last is None or prev is None:
                return None
            return {
                'current_price': float(last),
                'previous_close': float(prev)
            }
        except Exception:
            return None

def get_active_broker() -> Optional[BaseBrokerClient]:
    # Try Zerodha first
    try:
        client = ZerodhaClient()
        return client
    except Exception:
        pass
    return None 