"""
Form 4 Scanner — market-wide insider activity fetcher.
Uses EDGAR EFTS search API (no rate-limit issues) + direct XML parsing.
"""

import requests
import xml.etree.ElementTree as ET
import pandas as pd
import re
import time
import threading
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed
from functools import lru_cache

HEADERS   = {"User-Agent": "Form4InsiderScanner gerald@example.com"}
SEC_BASE  = "https://www.sec.gov"
DATA_BASE = "https://data.sec.gov"   # less rate-limited than www.sec.gov
EFTS_BASE = "https://efts.sec.gov"

# ── Rate limiter ──────────────────────────────────────────────────────────────
_last_req = 0.0
_req_lock = threading.Lock()

def _get(url: str, timeout: int = 12) -> requests.Response | None:
    """Rate-limited GET with retry (SEC allows ~10 req/sec)."""
    global _last_req
    with _req_lock:
        gap = time.time() - _last_req
        if gap < 0.15:
            time.sleep(0.15 - gap)
        _last_req = time.time()
    for attempt in range(3):
        try:
            r = requests.get(url, headers=HEADERS, timeout=timeout)
            if r.status_code == 429 or (r.status_code == 200 and "Request Rate Threshold" in r.text[:300]):
                wait = 5 * (attempt + 1)
                time.sleep(wait)
                continue
            return r
        except requests.exceptions.Timeout:
            if attempt == 2: return None
            time.sleep(1)
        except Exception:
            return None
    return None

# ── Ticker map ────────────────────────────────────────────────────────────────
@lru_cache(maxsize=1)
def get_ticker_map() -> dict:
    r = _get(f"{SEC_BASE}/files/company_tickers.json", timeout=20)
    if r is None or r.status_code != 200:
        return {}
    return {str(int(v["cik_str"])).zfill(10): v["ticker"] for v in r.json().values()}

# ── EFTS search: get list of Form 4 filing metadata ──────────────────────────
def fetch_filing_list(days: int = 7, max_results: int = 1000) -> list[dict]:
    """
    Use EDGAR EFTS search API to get Form 4 filing metadata.
    Returns list of dicts with: accession, cik, ticker, company, date
    """
    ticker_map = get_ticker_map()
    cutoff_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    today_date  = datetime.now().strftime("%Y-%m-%d")

    filings = []
    page_size = 200
    offset = 0

    while len(filings) < max_results:
        url = (f"{EFTS_BASE}/LATEST/search-index?forms=4"
               f"&dateRange=custom&startdt={cutoff_date}&enddt={today_date}"
               f"&from={offset}&size={page_size}")
        r = _get(url, timeout=30)
        if r is None or r.status_code != 200:
            break

        data = r.json()
        hits = data.get("hits", {}).get("hits", [])
        if not hits:
            break

        for hit in hits:
            src = hit.get("_source", {})
            file_id = hit.get("_id", "")  # format: "accession:filename.xml"

            # Extract accession + direct XML filename from hit _id
            parts_id = file_id.split(":")
            accession_raw = parts_id[0] if parts_id else ""
            xml_filename  = parts_id[1] if len(parts_id) > 1 else ""

            # Extract CIK from display_names or ciks
            ciks = src.get("ciks", [])
            # The issuer CIK is usually the last one (first is often the insider)
            cik = ""
            company = ""
            for name_entry in src.get("display_names", []):
                m = re.search(r'\(CIK (\d+)\)', name_entry)
                if m:
                    cik = str(int(m.group(1))).zfill(10)
                    company_name = name_entry.split("(CIK")[0].strip()
                    # Prefer the company (not personal name with ALL CAPS pattern)
                    if not any(c.islower() for c in company_name.replace(" ", "")):
                        # All caps = person name in EDGAR format, skip
                        pass
                    else:
                        company = company_name
                        break

            if not cik and ciks:
                cik = str(int(ciks[-1])).zfill(10)

            ticker = ticker_map.get(cik, "")
            file_date = src.get("file_date", "")

            if not accession_raw:
                continue

            filings.append({
                "accession":    accession_raw,
                "xml_filename": xml_filename,
                "cik":          cik,
                "ticker":       ticker,
                "company":      company,
                "date":         file_date,
            })

        offset += page_size
        if len(hits) < page_size:
            break

    return filings[:max_results]

# ── XML parsing ───────────────────────────────────────────────────────────────
def _txt(root, *paths) -> str:
    for path in paths:
        for el in root.findall(".//" + path):
            if el.text and el.text.strip():
                return el.text.strip()
    return ""

def _build_xml_url(cik_num: str, accession_raw: str, xml_filename: str = "") -> str:
    """Build direct URL to the Form 4 XML file."""
    accession_nodash = accession_raw.replace("-", "")
    base = f"{SEC_BASE}/Archives/edgar/data/{cik_num}/{accession_nodash}"
    if xml_filename:
        return f"{base}/{xml_filename}"
    # Fallback: try common filenames
    return f"{base}/primary_doc.xml"

def parse_form4_xml(xml_text: str, meta: dict) -> list:
    """Parse Form 4 XML → list of transaction row dicts."""
    try:
        root = ET.fromstring(xml_text)
    except Exception:
        return []

    ticker  = _txt(root, "issuerTradingSymbol") or meta.get("ticker", "")
    issuer  = _txt(root, "issuerName") or meta.get("company", "")
    insider = _txt(root, "rptOwnerName") or "Unknown"
    title   = _txt(root, "officerTitle") or ""
    is_dir  = _txt(root, "isDirector") == "1"
    is_off  = _txt(root, "isOfficer")  == "1"
    is_10pct= _txt(root, "isTenPercentOwner") == "1"

    if not title:
        parts = []
        if is_off:   parts.append("Officer")
        if is_dir:   parts.append("Director")
        if is_10pct: parts.append("10%+ Owner")
        title = " / ".join(parts) if parts else "Insider"

    rows = []
    for tx in root.findall(".//nonDerivativeTransaction"):
        try:
            code      = _txt(tx, "transactionCode") or "?"
            shares_s  = _txt(tx, "transactionShares/value",            "transactionShares")
            price_s   = _txt(tx, "transactionPricePerShare/value",     "transactionPricePerShare")
            date_s    = _txt(tx, "transactionDate/value",              "transactionDate") or meta["date"]
            ad_code   = _txt(tx, "transactionAcquiredDisposedCode/value", "transactionAcquiredDisposedCode")
            remaining = _txt(tx, "sharesOwnedFollowingTransaction/value", "sharesOwnedFollowingTransaction")
            is_10b5   = _txt(tx, "nonDerivativeTradingArrangement") == "1"

            shares = float(shares_s) if shares_s else 0.0
            price  = float(price_s)  if price_s  else None
            value  = shares * price  if price     else None

            rows.append({
                "ticker":      ticker.upper() if ticker else "",
                "company":     issuer,
                "insider":     insider,
                "title":       title,
                "is_director": is_dir,
                "is_officer":  is_off,
                "code":        code,
                "acquired":    ad_code,
                "shares":      shares,
                "price":       price,
                "value":       value,
                "shares_after":float(remaining) if remaining else None,
                "is_10b5":     is_10b5,
                "tx_date":     date_s,
                "filing_date": meta["date"],
                "cik":         meta["cik"],
                "accession":   meta["accession"],
            })
        except Exception:
            continue
    return rows

def fetch_filing_rows(meta: dict) -> list:
    """Fetch + parse one Form 4 filing using direct XML URL."""
    cik_num = str(int(meta["cik"])) if meta["cik"] else ""
    if not cik_num:
        return []
    xml_url = _build_xml_url(cik_num, meta["accession"], meta.get("xml_filename", ""))
    r = _get(xml_url, timeout=12)
    if r is None or r.status_code != 200:
        return []
    if "<ownershipDocument" not in r.text[:500]:
        return []
    return parse_form4_xml(r.text, meta)

# ── Main scanner ──────────────────────────────────────────────────────────────
def scan(days: int = 7, max_filings: int = 500, workers: int = 6,
         progress_callback=None) -> pd.DataFrame:
    """
    Scan market-wide Form 4 filings.
    Returns a DataFrame of all non-derivative transactions.
    """
    # Step 1: Get filing list from EFTS (fast, no rate limit issues)
    filing_list = fetch_filing_list(days=days, max_results=max_filings)
    if not filing_list:
        return pd.DataFrame()

    # Deduplicate
    seen = set()
    unique = []
    for f in filing_list:
        if f["accession"] not in seen:
            seen.add(f["accession"])
            unique.append(f)

    # Prioritize known tickers
    with_tick = [f for f in unique if f["ticker"]]
    without   = [f for f in unique if not f["ticker"]]
    ordered   = (with_tick + without)[:max_filings]

    total = len(ordered)
    if progress_callback:
        progress_callback(0, total)

    # Step 2: Parallel XML fetch + parse
    all_rows = []
    done = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futures = {ex.submit(fetch_filing_rows, m): m for m in ordered}
        for future in as_completed(futures):
            try:
                rows = future.result()
                if rows:
                    all_rows.extend(rows)
            except Exception:
                pass
            done += 1
            if progress_callback:
                progress_callback(done, total)

    if not all_rows:
        return pd.DataFrame()

    df = pd.DataFrame(all_rows)
    df["tx_date"]     = pd.to_datetime(df["tx_date"],     errors="coerce")
    df["filing_date"] = pd.to_datetime(df["filing_date"], errors="coerce")
    df["shares"]      = pd.to_numeric(df["shares"],       errors="coerce").fillna(0)
    df["price"]       = pd.to_numeric(df["price"],        errors="coerce")
    df["value"]       = pd.to_numeric(df["value"],        errors="coerce")

    return df.sort_values("tx_date", ascending=False, na_position="last").reset_index(drop=True)


if __name__ == "__main__":
    print("Testing scanner — last 3 days, 100 filings...")
    df = scan(days=3, max_filings=100, workers=5)
    print(f"Total rows:      {len(df)}")
    print(f"Unique tickers:  {df['ticker'].nunique() if not df.empty else 0}")
    if not df.empty:
        buys = df[df["code"] == "P"]
        print(f"Open mkt buys:   {len(buys)}")
        if not buys.empty:
            print(buys[["ticker","insider","title","shares","value","tx_date"]].head(8).to_string())
