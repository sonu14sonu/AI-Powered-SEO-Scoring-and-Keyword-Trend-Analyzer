import re
from collections import Counter
from statistics import mean

# Try to import optional dependencies
try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False

try:
    from pytrends.request import TrendReq
    PYTRENDS_AVAILABLE = True
except ImportError:
    PYTRENDS_AVAILABLE = False


def _slope_from_series(values):
    """Calculate linear regression slope from a series of values."""
    if not values or len(values) < 2:
        return 0.0
    xs = list(range(len(values)))
    ys = list(values)
    if NUMPY_AVAILABLE:
        try:
            a, _ = np.polyfit(xs, ys, 1)
            return float(a)
        except Exception:
            pass
    x_mean = mean(xs)
    y_mean = mean(ys)
    num = sum((x - x_mean) * (y - y_mean) for x, y in zip(xs, ys))
    den = sum((x - x_mean) ** 2 for x in xs) or 1e-9
    return num / den


def get_trend_from_pytrends(keyword, geo="", timeframe="today 12-m", retries=3):
    """Fetch trend data from Google Trends via pytrends library with retry logic."""
    if not PYTRENDS_AVAILABLE:
        return {"success": False, "reason": "pytrends_missing"}
    
    import time
    
    for attempt in range(retries):
        try:
            pytrends = TrendReq(hl="en-US", tz=330)
            pytrends.build_payload([keyword], timeframe=timeframe, geo=geo, gprop="")
            df = pytrends.interest_over_time()
            
            if df.empty:
                return {"success": False, "reason": "no_data_available"}
            
            series = df[keyword].astype(float).tolist()
            slope = _slope_from_series(series)
            
            if slope > 0.05:
                status = "Rising"
            elif slope < -0.05:
                status = "Falling"
            else:
                status = "Stable"
            
            return {
                "success": True,
                "series": series,
                "slope": float(slope),
                "status": status,
                "source": "pytrends",
                "avg_interest": float(sum(series) / len(series)) if series else 0
            }
        except Exception as e:
            error_msg = str(e)
            print(f"Attempt {attempt + 1}/{retries} failed for '{keyword}': {error_msg}")
            
            if attempt < retries - 1:
                wait_time = 2 ** attempt  # Exponential backoff: 1s, 2s, 4s
                print(f"Retrying in {wait_time} seconds...")
                time.sleep(wait_time)
            else:
                print(f"All retries exhausted for '{keyword}'")
                return {"success": False, "reason": f"pytrends_error: {error_msg}"}


def heuristic_trend_from_page(keyword, scraped):
    """Fallback: Estimate trend status using heuristic scoring from page content."""
    if scraped is None:
        return {"success": False, "reason": "no_scraped_data"}
    
    k = keyword.lower().strip()
    visible = (scraped.get("visible_text") or "").lower()
    
    # Simple scoring: check if keyword appears in content
    if k in visible:
        return {
            "success": True,
            "heuristic_score": 0.7,
            "status": "Rising",
            "source": "heuristic_fallback",
            "reason": "Keyword found in page content"
        }
    else:
        return {
            "success": True,
            "heuristic_score": 0.3,
            "status": "Stable",
            "source": "heuristic_fallback",
            "reason": "Keyword not found in page content"
        }


def get_trends_for_keywords(keywords, scraped=None, geo="", use_pytrends=True):
    """Analyze trend status for a list of keywords using pytrends with heuristic fallback."""
    results = {}
    
    if not PYTRENDS_AVAILABLE:
        return {kw: {"success": False, "reason": "pytrends_not_installed"} for kw in keywords}
    
    for kw in keywords:
        print(f"Fetching pytrends data for keyword: '{kw}'")
        info = get_trend_from_pytrends(kw, geo=geo)
        
        if info.get("success"):
            print(f"✓ Success for '{kw}': {info['status']} (slope: {info['slope']:.4f})")
            results[kw] = info
        else:
            print(f"✗ Pytrends failed for '{kw}': {info.get('reason')}")
            
            # Fallback to heuristic if pytrends fails
            if scraped is not None:
                print(f"  → Using heuristic fallback for '{kw}'")
                fallback_info = heuristic_trend_from_page(kw, scraped)
                results[kw] = fallback_info
            else:
                results[kw] = info
    
    return results