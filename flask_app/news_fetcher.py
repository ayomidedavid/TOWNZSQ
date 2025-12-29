"""Minimal news_fetcher shim.

This file provides a small fetch_state_news(state, max_results=None) function
so imports from `flask_app.app` succeed when the richer fetcher isn't present.

If you have the full fetcher implementation, replace this file with it.
"""
import time
from typing import List, Dict


def fetch_state_news(state: str, max_results: int = None) -> List[Dict]:
    """Return an empty list (placeholder). The real implementation should
    call an external news API and return normalized article dicts.
    """
    print(f"[news_fetcher shim] fetch_state_news called for state={state}, max_results={max_results}")
    time.sleep(0.1)
    return []
