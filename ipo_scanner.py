import re
import math
import requests
import pandas as pd
from bs4 import BeautifulSoup
from typing import List, Dict, Optional
import logging

from config import REQUEST_HEADERS

BASE_URL = "https://www.chittorgarh.com"
MAIN_IPO_URL = f"{BASE_URL}/ipo/"
ONGOING_IPO_URL = f"{BASE_URL}/report/ongoing-ipo/142/"
FALLBACK_ONGOING_URL = f"{BASE_URL}/ipo/ipo_list.asp?status=O"
CALENDAR_URL = f"{BASE_URL}/report/ipo-calendar/191/"

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def _build_session() -> requests.Session:
    s = requests.Session()
    # Add headers with Referer
    headers = dict(REQUEST_HEADERS)
    headers.setdefault('Referer', BASE_URL + '/')
    headers.setdefault('Connection', 'keep-alive')
    headers.setdefault('Cache-Control', 'no-cache')
    s.headers.update(headers)
    # Warm cookies
    try:
        s.get(BASE_URL + '/', timeout=10)
    except Exception:
        pass
    return s


def _text(el) -> str:
    if not el:
        return ""
    return re.sub(r"\s+", " ", el.get_text(strip=True))


def _parse_money_cr(value: str) -> Optional[float]:
    if not value:
        return None
    s = value.replace(",", "").replace("₹", "").replace("Rs.", "").strip()
    m = re.search(r"([0-9]*\.?[0-9]+)\s*Cr", s, re.IGNORECASE)
    if m:
        try:
            return float(m.group(1))
        except Exception:
            return None
    try:
        return float(s)
    except Exception:
        return None


def _parse_int(value: str) -> Optional[int]:
    if not value:
        return None
    s = re.sub(r"[^0-9]", "", value)
    try:
        return int(s) if s else None
    except Exception:
        return None


def _parse_price_band(value: str) -> Dict[str, Optional[float]]:
    if not value:
        return {"low": None, "high": None}
    s = value.replace(",", "")
    nums = [n for n in re.findall(r"[0-9]*\.?[0-9]+", s)]
    if not nums:
        return {"low": None, "high": None}
    if len(nums) == 1:
        v = float(nums[0])
        return {"low": v, "high": v}
    return {"low": float(nums[0]), "high": float(nums[-1])}


def _extract_table_dicts(table) -> List[Dict[str, str]]:
    headers = [ _text(th).lower() for th in table.find_all('th') ]
    rows: List[Dict[str, str]] = []
    for tr in table.find_all('tr'):
        tds = tr.find_all('td')
        if not tds:
            continue
        cells = [ _text(td) for td in tds ]
        row: Dict[str, str] = {}
        if headers and len(headers) == len(cells):
            for h, c in zip(headers, cells):
                row[h] = c
        else:
            for i, c in enumerate(cells):
                row[f"col_{i}"] = c
        row['__row_el'] = tr
        rows.append(row)
    return rows


def fetch_main_ipo_page(session: Optional[requests.Session] = None) -> List[Dict]:
    """Fetch IPOs from the main IPO page which has current data"""
    s = session or _build_session()
    try:
        logger.info(f"Fetching main IPO page: {MAIN_IPO_URL}")
        r = s.get(MAIN_IPO_URL, timeout=15)
        r.raise_for_status()
        logger.info(f"Main IPO page response status: {r.status_code}")
        soup = BeautifulSoup(r.text, 'html.parser')
        tables = soup.find_all('table')
        logger.info(f"Found {len(tables)} tables on main IPO page")
        
        # Look for the table with IPO data (has Company Name, Open, Close, Status headers)
        target = None
        target_index = -1
        for i, table in enumerate(tables):
            headers = [th.get_text(strip=True).lower() for th in table.find_all('th')]
            logger.info(f"Table {i} headers: {headers}")
            if headers and 'company name' in headers and 'open' in headers and 'close' in headers:
                target = table
                target_index = i
                logger.info(f"Found target IPO table at index {i}")
                break
        
        if target is None:
            logger.warning("No IPO data table found on main page")
            return []
        
        rows = target.find_all('tr')[1:]  # Skip header row
        logger.info(f"Found {len(rows)} IPO rows in table")
        
        out: List[Dict] = []
        for row in rows:
            cells = row.find_all(['td', 'th'])
            if len(cells) < 4:
                continue
                
            company_name = _text(cells[0])
            open_date = _text(cells[1])
            close_date = _text(cells[2])
            status = _text(cells[3])
            
            if not company_name:
                continue
                
            # Only include Current and Upcoming IPOs
            if status.lower() not in ['current', 'upcoming']:
                continue
            
            # Try to extract detail URL from the company name cell
            detail_url = None
            link = cells[0].find('a')
            if link and link.get('href'):
                href = link.get('href')
                detail_url = href if href.startswith('http') else BASE_URL + href
            
            out.append({
                'name': company_name,
                'detail_url': detail_url,
                'open': open_date,
                'close': close_date,
                'price_band': '',  # Not available on main table
                'lot_size': None,
                'issue_size_cr': None,
                'status': status,
                'source': 'chittorgarh_main_page'
            })
        
        logger.info(f"Main page fetch returned {len(out)} IPOs")
        return out
        
    except Exception as e:
        logger.error(f"Main page fetch failed: {e}")
        return []


def fetch_ongoing_ipos_primary(session: Optional[requests.Session] = None) -> List[Dict]:
    s = session or _build_session()
    try:
        logger.info(f"Fetching primary IPO URL: {ONGOING_IPO_URL}")
        r = s.get(ONGOING_IPO_URL, timeout=15)
        r.raise_for_status()
        logger.info(f"Primary URL response status: {r.status_code}")
        soup = BeautifulSoup(r.text, 'html.parser')
        tables = soup.find_all('table')
        logger.info(f"Found {len(tables)} tables on primary page")
        target = None
        for i, tbl in enumerate(tables):
            headers = [t.get_text(strip=True).lower() for t in tbl.find_all('th')]
            logger.info(f"Table {i} headers: {headers}")
            if not headers:
                continue
            if any('ipo name' in h or 'company' in h for h in headers) and any('open' in h or 'bidding start' in h for h in headers):
                target = tbl
                logger.info(f"Found target table {i}")
                break
        if target is None:
            logger.warning("No target table found on primary page")
            return []
        rows = _extract_table_dicts(target)
        logger.info(f"Extracted {len(rows)} rows from primary table")
        out: List[Dict] = []
        for row in rows:
            tr = row.get('__row_el')
            if tr is None:
                continue
            tds = tr.find_all('td')
            if not tds:
                continue
            name_a = tds[0].find('a')
            name = _text(name_a or tds[0])
            if not name:
                continue
            href = name_a.get('href') if name_a else None
            detail_url = href if (href and href.startswith('http')) else (BASE_URL + href if href else None)
            lower_keys = {k.lower(): v for k, v in row.items()}
            open_date = lower_keys.get('open') or lower_keys.get('bidding start') or lower_keys.get('bidding starts') or ''
            close_date = lower_keys.get('close') or lower_keys.get('bidding end') or lower_keys.get('bidding ends') or ''
            price_band = lower_keys.get('price band') or lower_keys.get('price') or ''
            lot_size = _parse_int(lower_keys.get('lot size') or lower_keys.get('lot') or '')
            issue_size_cr = _parse_money_cr(lower_keys.get('issue size') or lower_keys.get('issue size (cr)') or '')
            out.append({
                'name': name,
                'detail_url': detail_url,
                'open': open_date,
                'close': close_date,
                'price_band': price_band,
                'lot_size': lot_size,
                'issue_size_cr': issue_size_cr,
                'source': 'chittorgarh_primary'
            })
        logger.info(f"Primary fetch returned {len(out)} IPOs")
        return out
    except Exception as e:
        logger.error(f"Primary fetch failed: {e}")
        return []


def fetch_ongoing_ipos_fallback(session: Optional[requests.Session] = None) -> List[Dict]:
    s = session or _build_session()
    try:
        logger.info(f"Fetching fallback IPO URL: {FALLBACK_ONGOING_URL}")
        r = s.get(FALLBACK_ONGOING_URL, timeout=15)
        r.raise_for_status()
        logger.info(f"Fallback URL response status: {r.status_code}")
        soup = BeautifulSoup(r.text, 'html.parser')
        tables = soup.find_all('table')
        logger.info(f"Found {len(tables)} tables on fallback page")
        target = None
        for i, tbl in enumerate(tables):
            headers = [t.get_text(strip=True).lower() for t in tbl.find_all('th')]
            if not headers:
                continue
            if any('ipo name' in h or 'company' in h for h in headers):
                target = tbl
                logger.info(f"Found target table {i} on fallback")
                break
        if target is None:
            logger.warning("No target table found on fallback page")
            return []
        rows = _extract_table_dicts(target)
        logger.info(f"Extracted {len(rows)} rows from fallback table")
        out: List[Dict] = []
        for row in rows:
            tr = row.get('__row_el')
            if tr is None:
                continue
            tds = tr.find_all('td')
            if not tds:
                continue
            name_a = tds[0].find('a')
            name = _text(name_a or tds[0])
            if not name:
                continue
            href = name_a.get('href') if name_a else None
            detail_url = href if (href and href.startswith('http')) else (BASE_URL + href if href else None)
            lower_keys = {k.lower(): v for k, v in row.items()}
            open_date = lower_keys.get('open') or lower_keys.get('bidding start') or ''
            close_date = lower_keys.get('close') or lower_keys.get('bidding end') or ''
            price_band = lower_keys.get('price band') or lower_keys.get('price') or ''
            lot_size = _parse_int(lower_keys.get('lot size') or lower_keys.get('lot') or '')
            issue_size_cr = _parse_money_cr(lower_keys.get('issue size') or lower_keys.get('issue size (cr)') or '')
            out.append({
                'name': name,
                'detail_url': detail_url,
                'open': open_date,
                'close': close_date,
                'price_band': price_band,
                'lot_size': lot_size,
                'issue_size_cr': issue_size_cr,
                'source': 'chittorgarh_fallback'
            })
        logger.info(f"Fallback fetch returned {len(out)} IPOs")
        return out
    except Exception as e:
        logger.error(f"Fallback fetch failed: {e}")
        return []


def fetch_ongoing_ipos_calendar(session: Optional[requests.Session] = None) -> List[Dict]:
    s = session or _build_session()
    try:
        logger.info(f"Fetching calendar IPO URL: {CALENDAR_URL}")
        r = s.get(CALENDAR_URL, timeout=15)
        r.raise_for_status()
        logger.info(f"Calendar URL response status: {r.status_code}")
        soup = BeautifulSoup(r.text, 'html.parser')
        tables = soup.find_all('table')
        logger.info(f"Found {len(tables)} tables on calendar page")
        target = None
        for i, tbl in enumerate(tables):
            headers = [t.get_text(strip=True).lower() for t in tbl.find_all('th')]
            if not headers:
                continue
            if any('ipo name' in h or 'company' in h for h in headers) and any('open' in h for h in headers):
                target = tbl
                logger.info(f"Found target table {i} on calendar")
                break
        if target is None:
            logger.warning("No target table found on calendar page")
            return []
        rows = _extract_table_dicts(target)
        logger.info(f"Extracted {len(rows)} rows from calendar table")
        out: List[Dict] = []
        for row in rows:
            tr = row.get('__row_el')
            if tr is None:
                continue
            tds = tr.find_all('td')
            if not tds:
                continue
            name_a = tds[0].find('a')
            name = _text(name_a or tds[0])
            if not name:
                continue
            href = name_a.get('href') if name_a else None
            detail_url = href if (href and href.startswith('http')) else (BASE_URL + href if href else None)
            lower_keys = {k.lower(): v for k, v in row.items()}
            open_date = lower_keys.get('open') or ''
            close_date = lower_keys.get('close') or ''
            price_band = lower_keys.get('price band') or lower_keys.get('price') or ''
            lot_size = _parse_int(lower_keys.get('lot size') or lower_keys.get('lot') or '')
            issue_size_cr = _parse_money_cr(lower_keys.get('issue size') or lower_keys.get('issue size (cr)') or '')
            out.append({
                'name': name,
                'detail_url': detail_url,
                'open': open_date,
                'close': close_date,
                'price_band': price_band,
                'lot_size': lot_size,
                'issue_size_cr': issue_size_cr,
                'source': 'chittorgarh_calendar'
            })
        logger.info(f"Calendar fetch returned {len(out)} IPOs")
        return out
    except Exception as e:
        logger.error(f"Calendar fetch failed: {e}")
        return []


def fetch_ongoing_ipos() -> List[Dict]:
    s = _build_session()
    logger.info("Starting IPO fetch process")
    
    # Try main IPO page first (this has the current data)
    try:
        out = fetch_main_ipo_page(s)
        if out:
            logger.info(f"Main IPO page successful: {len(out)} IPOs")
            return out
    except Exception as e:
        logger.error(f"Main IPO page failed: {e}")
    
    try:
        out = fetch_ongoing_ipos_primary(s)
        if out:
            logger.info(f"Primary source successful: {len(out)} IPOs")
            return out
    except Exception as e:
        logger.error(f"Primary source failed: {e}")
    
    try:
        out = fetch_ongoing_ipos_fallback(s)
        if out:
            logger.info(f"Fallback source successful: {len(out)} IPOs")
            return out
    except Exception as e:
        logger.error(f"Fallback source failed: {e}")
    
    try:
        out = fetch_ongoing_ipos_calendar(s)
        if out:
            logger.info(f"Calendar source successful: {len(out)} IPOs")
            return out
    except Exception as e:
        logger.error(f"Calendar source failed: {e}")
    
    logger.warning("All sources failed, no IPO data available")
    return []


def fetch_financials_from_detail(url: str) -> Dict:
    try:
        if not url:
            return {}
        s = _build_session()
        r = s.get(url, timeout=15)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, 'html.parser')
        tables = soup.find_all('table')
        target = None
        for tbl in tables:
            headers = [t.get_text(strip=True).lower() for t in tbl.find_all('th')]
            if not headers:
                continue
            if ('total revenue' in headers or 'revenue' in headers or 'income' in headers) and ('profit after tax' in headers or 'pat' in headers or 'net profit' in headers):
                target = tbl
                break
        if target is None:
            return {}
        rows = target.find_all('tr')
        data_rows = []
        for tr in rows[1:]:
            tds = tr.find_all(['td', 'th'])
            if len(tds) < 3:
                continue
            vals = [ _text(td) for td in tds ]
            data_rows.append(vals)
        if len(data_rows) == 0:
            return {}
        last = data_rows[-1]
        prev = data_rows[-2] if len(data_rows) > 1 else None
        header_texts = [t.get_text(strip=True).lower() for t in target.find_all('th')]
        rev_idx = None
        pat_idx = None
        for i, h in enumerate(header_texts):
            if 'total revenue' in h or h == 'revenue' or 'income' in h:
                rev_idx = i
            if 'profit after tax' in h or h == 'pat' or 'net profit' in h:
                pat_idx = i
        if rev_idx is None and len(last) >= 3:
            rev_idx = 2
        if pat_idx is None and len(last) >= 4:
            pat_idx = 3
        def to_cr(x: str) -> Optional[float]:
            if not x:
                return None
            s = x.replace(",", "").replace("₹", "").strip()
            m = re.search(r"([0-9]*\.?[0-9]+)", s)
            if not m:
                return None
            try:
                return float(m.group(1))
            except Exception:
                return None
        last_rev = to_cr(last[rev_idx]) if rev_idx is not None and rev_idx < len(last) else None
        last_pat = to_cr(last[pat_idx]) if pat_idx is not None and pat_idx < len(last) else None
        prev_rev = to_cr(prev[rev_idx]) if (prev is not None and rev_idx is not None and rev_idx < len(prev)) else None
        return {
            'last_year_revenue_cr': last_rev,
            'last_year_pat_cr': last_pat,
            'prev_year_revenue_cr': prev_rev,
        }
    except Exception:
        return {}


def score_ipo(ipo: Dict, fin: Dict) -> Dict:
    score = 0.0
    reasons: List[str] = []
    
    # Status bonus (Current IPOs get priority)
    status = ipo.get('status', '').lower()
    if status == 'current':
        score += 20
        reasons.append('Currently open for subscription')
    elif status == 'upcoming':
        score += 10
        reasons.append('Opening soon')
    
    sz = ipo.get('issue_size_cr')
    if isinstance(sz, (int, float)):
        if sz <= 500:
            score += 10; reasons.append('Small/Medium issue size')
        elif sz <= 2000:
            score += 5; reasons.append('Mid issue size')
        else:
            score -= 5; reasons.append('Large issue size')
    rev = fin.get('last_year_revenue_cr')
    pat = fin.get('last_year_pat_cr')
    prev_rev = fin.get('prev_year_revenue_cr')
    if isinstance(rev, (int, float)) and isinstance(prev_rev, (int, float)) and prev_rev > 0:
        growth = (rev - prev_rev) / prev_rev * 100
        if growth >= 20:
            score += 30; reasons.append('Revenue growth strong')
        elif growth >= 10:
            score += 20; reasons.append('Revenue growth moderate')
        elif growth < 0:
            score -= 10; reasons.append('Revenue decline')
    if isinstance(rev, (int, float)) and isinstance(pat, (int, float)) and rev > 0:
        margin = (pat / rev) * 100
        if margin >= 10:
            score += 30; reasons.append('Healthy profit margins')
        elif margin >= 5:
            score += 15; reasons.append('Decent profit margins')
        elif isinstance(pat, (int, float)) and pat < 0:
            score -= 20; reasons.append('Loss-making')
    pb = _parse_price_band(ipo.get('price_band') or '')
    if pb['low'] and pb['high']:
        spread = (pb['high'] - pb['low']) / pb['low'] * 100 if pb['low'] else 0
        if spread <= 5:
            score += 5; reasons.append('Tight price band')
    rec = 'Neutral'
    if score >= 60:
        rec = 'Apply'
    elif score <= 30:
        rec = 'Avoid'
    return {
        **ipo,
        **fin,
        'score': round(score, 2),
        'recommendation': rec,
        'reasons': reasons
    }


def get_ongoing_ipos_scored(limit: int = 20) -> List[Dict]:
    ipos = fetch_ongoing_ipos()
    out: List[Dict] = []
    for ipo in ipos[:limit]:
        fin = fetch_financials_from_detail(ipo.get('detail_url'))
        out.append(score_ipo(ipo, fin))
    out = sorted(out, key=lambda x: x.get('score', 0), reverse=True)
    logger.info(f"Final scored IPOs: {len(out)}")
    return out 