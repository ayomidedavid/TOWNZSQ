"""Crawl politics sources listed in `newsgather.POLITICS_SOURCES`.

This script will:
- Import `POLITICS_SOURCES` from `newsgather.py`.
- For each source (or a single --source), fetch the listing page.
- Extract candidate article links (heuristic filtering).
- Fetch each article page and extract main text using one of:
    1. readability (readability-lxml) if available
    2. newspaper (newspaper3k) if available
    3. fallback: longest contiguous <p> text found in the page
- Optionally save extracted articles to a JSON cache file under `.cache/`.

Usage examples:
    # Crawl Lagos sources, limit to 5 articles per source and persist
    python crawl_from_newsgather.py --source "Punch" --max 5 --delay 1 --persist

    # Crawl all sources, don't persist, just print
    python crawl_from_newsgather.py --max 3

Note: run this from project root or `flask_app` folder. Requires `requests` and `beautifulsoup4`.
"""

import os
import sys
# Ensure parent folder (project root) is on sys.path so `flask_app` package is importable
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import time
import json
import argparse
import logging
# Import Flask app for optional DB persistence
from flask_app.app import app
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
import re
from datetime import datetime, date
import json as _json
import csv

# Optional extractors
try:
    from readability import Document
except Exception:
    Document = None

try:
    from newspaper import Article as NewspaperArticle
except Exception:
    NewspaperArticle = None

# Import source list
from newsgather import POLITICS_SOURCES

CACHE_DIR = os.path.join(os.path.dirname(__file__), '.cache')
os.makedirs(CACHE_DIR, exist_ok=True)

logging.basicConfig(level=logging.INFO)


def is_same_domain(base, url):
    try:
        b = urlparse(base).netloc
        u = urlparse(url).netloc
        return b == u
    except Exception:
        return False


def heuristics_filter(base_url, href):
    if not href:
        return False
    # Ignore anchors and javascript
    if href.startswith('#') or href.startswith('mailto:') or href.startswith('javascript:'):
        return False
    # Build absolute
    full = urljoin(base_url, href)
    # Only same domain
    if not is_same_domain(base_url, full):
        return False
    # Exclude category/tag pages
    lower = full.lower()
    excluded = ('/category/', '/tag/', '/tags/', '/topic/', '/topics/', '/author/', '/privacy', '/terms', '/about', '?')
    if any(part in lower for part in excluded):
        return False
    # Must look article-like: contain a year or a digit or have more than 3 path segments
    path = urlparse(full).path
    segments = [s for s in path.split('/') if s]
    if any(seg.isdigit() for seg in segments):
        return True
    if len(segments) >= 3:
        return True
    # If last segment contains hyphen (common in article slugs)
    if '-' in (segments[-1] if segments else ''):
        return True
    return False


def _parse_date_from_iso(s):
    try:
        # Handle common ISO formats
        return datetime.fromisoformat(s.replace('Z', '+00:00'))
    except Exception:
        try:
            # fallback: try timestamp
            return datetime.utcfromtimestamp(float(s))
        except Exception:
            return None


def extract_main_text(url, html):
    # Try readability
    # We'll try to extract a publish date alongside title/text when possible.
    # We'll return (title, text, published_dt_or_None)
    try:
        if Document:
            doc = Document(html)
            title = doc.short_title()
            content_html = doc.summary()
            soup = BeautifulSoup(content_html, 'html.parser')
            text = '\n\n'.join(p.get_text(strip=True) for p in soup.find_all('p') if p.get_text(strip=True))
            # readability doesn't expose date; we'll attempt to parse from the original html below
            if text:
                # fall through to date extraction via soup of full page
                pass
    except Exception:
        pass

    # Try newspaper3k
    newspaper_obj = None
    try:
        if NewspaperArticle:
            a = NewspaperArticle(url)
            a.download(input_html=html)
            a.parse()
            newspaper_obj = a
            title = a.title or title
            text = a.text or text
            # continue to attempt date extraction below
    except Exception:
        newspaper_obj = None

    # Fallback: longest block of <p>
    try:
        soup = BeautifulSoup(html, 'html.parser')
        paragraphs = [p.get_text(strip=True) for p in soup.find_all('p')]
        # join contiguous paragraphs
        if not paragraphs:
            # as last resort, return body text
            body = soup.get_text(separator='\n')
            title = (soup.title.string if soup.title else url) if not title else title
            text = body.strip()
        else:
            # Return all paragraphs as joined text
            text = '\n\n'.join(paragraphs)
            title = (soup.title.string if soup.title else url) if not title else title

        # Attempt to extract a publish date from meta tags, JSON-LD, or known tags
        published_dt = None

        # 1) newspaper3k provided date
        try:
            if newspaper_obj and getattr(newspaper_obj, 'publish_date', None):
                published_dt = newspaper_obj.publish_date
        except Exception:
            published_dt = None

        # 2) common meta tags
        if not published_dt:
            meta_names = [
                ('meta', {'property': 'article:published_time'}),
                ('meta', {'name': 'pubdate'}),
                ('meta', {'name': 'publication_date'}),
                ('meta', {'name': 'date'}),
                ('meta', {'itemprop': 'datePublished'}),
                ('meta', {'name': 'DC.date.issued'})
            ]
            for tag, attrs in meta_names:
                try:
                    m = soup.find(tag, attrs=attrs)
                    if m and m.get('content'):
                        pd = _parse_date_from_iso(m.get('content'))
                        if pd:
                            published_dt = pd
                            break
                except Exception:
                    continue

        # 3) JSON-LD
        if not published_dt:
            try:
                for script in soup.find_all('script', type='application/ld+json'):
                    try:
                        data = _json.loads(script.string or '{}')
                    except Exception:
                        continue
                    # data may be a list or dict
                    items = data if isinstance(data, list) else [data]
                    for it in items:
                        if not isinstance(it, dict):
                            continue
                        for key in ('datePublished', 'dateCreated', 'dateModified'):
                            if key in it:
                                pd = _parse_date_from_iso(it[key])
                                if pd:
                                    published_dt = pd
                                    break
                        if published_dt:
                            break
                    if published_dt:
                        break
            except Exception:
                pass

        # 4) try time tag
        if not published_dt:
            try:
                t = soup.find('time')
                if t and (t.get('datetime') or t.string):
                    txt = t.get('datetime') or t.string
                    pd = _parse_date_from_iso(txt.strip()) if txt else None
                    if pd:
                        published_dt = pd
            except Exception:
                pass

        # 5) fallback: try to parse yyyy/mm or yyyy-mm from the url
        if not published_dt:
            m = re.search(r'/(20\d{2})[/-](0[1-9]|1[0-2])', url)
            if m:
                y = int(m.group(1))
                mo = int(m.group(2))
                try:
                    published_dt = datetime(y, mo, 1)
                except Exception:
                    published_dt = None

        return title, text, published_dt
    except Exception:
        return None, None, None


def infer_state_from_text(title, text):
    """Try to infer a Nigerian state from title/text. Returns 'National' if none found."""
    states = [
        'Abia', 'Adamawa', 'Akwa Ibom', 'Anambra', 'Bauchi', 'Bayelsa', 'Benue', 'Borno', 'Cross River',
        'Delta', 'Ebonyi', 'Edo', 'Ekiti', 'Enugu', 'Gombe', 'Imo', 'Jigawa', 'Kaduna', 'Kano', 'Katsina',
        'Kebbi', 'Kogi', 'Kwara', 'Lagos', 'Nasarawa', 'Niger', 'Ogun', 'Ondo', 'Osun', 'Oyo', 'Plateau',
        'Rivers', 'Sokoto', 'Taraba', 'Yobe', 'Zamfara', 'FCT'
    ]
    # aliases
    aliases = {'Abuja': 'FCT', 'Federal Capital Territory': 'FCT'}
    # NEW BEHAVIOR: check the TITLE only for a state. If no state is present in the title,
    # mark the article as 'All' so it can be shown platform-wide.
    title_text = (title or '')
    hay_title = title_text.lower()
    # check aliases first in title
    for a_key, a_val in aliases.items():
        if re.search(r"\b" + re.escape(a_key.lower()) + r"\b", hay_title):
            return a_val
    # check states in title
    for s in states:
        if re.search(r"\b" + re.escape(s.lower()) + r"\b", hay_title):
            return s
    # If not found in title, consider it global (show on all platforms)
    return 'All'


def crawl_source(name, url, max_per_source=None, delay=1.0, persist=False, persist_db=False, since=None):
    logging.info('Crawling source %s -> %s', name, url)
    try:
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, 'html.parser')
    except Exception as e:
        logging.exception('Failed to fetch source page: %s', e)
        return []

    # Collect candidate links
    links = set()
    for a in soup.find_all('a', href=True):
        href = a['href']
        if heuristics_filter(url, href):
            full = urljoin(url, href)
            links.add(full)

    logging.info('Found %d candidate links for %s', len(links), name)

    results = []
    count = 0
    for link in sorted(links):
        if max_per_source and count >= max_per_source:
            break
        try:
            logging.info('Fetching article: %s', link)
            r = requests.get(link, timeout=15)
            r.raise_for_status()
            title, text, published_dt = extract_main_text(link, r.text)
            if not text or len(text) < 200:
                logging.info('Skipped (too short) %s', link)
                continue

            # If a since cutoff was provided, filter out older articles
            if since and published_dt:
                try:
                    if isinstance(since, date):
                        cutoff_date = since
                    else:
                        cutoff_date = datetime.strptime(str(since), '%Y-%m-%d').date()
                    if published_dt.date() < cutoff_date:
                        logging.info('Skipped (older than since=%s) %s (published=%s)', cutoff_date, link, published_dt)
                        continue
                except Exception:
                    logging.exception('Failed to compare published date')

            item = {'source': name, 'url': link, 'title': title, 'text': text, 'published_at': published_dt.isoformat() if published_dt else None}
            results.append(item)
            count += 1
            time.sleep(delay)
        except Exception:
            logging.exception('Failed to fetch or parse article %s', link)
            continue

    # Optionally persist to cache
    if persist and results:
        cache_file = os.path.join(CACHE_DIR, f'crawled_{name.lower().replace(" ","_")}.json')
        try:    
            with open(cache_file, 'w', encoding='utf-8') as fh:
                json.dump({'fetched_at': int(time.time()), 'articles': results}, fh, ensure_ascii=False)
            logging.info('Wrote %d articles to %s', len(results), cache_file)
        except Exception:
            logging.exception('Failed to write cache')

    # Optionally persist into the application's DB using the News model

    if persist_db and results:
        try:
            from flask_app.models import db, News
            with app.app_context():
                added = 0
                for a in results:
                    url = a.get('url')
                    if not url:
                        continue
                    # avoid duplicates by URL
                    if News.query.filter_by(url=url).first():
                        continue
                    # Infer a Nigerian state from the article text/title; default to 'National'
                    detected_state = infer_state_from_text(a.get('title'), a.get('text'))
                    logging.info('Inferred state=%s for url=%s', detected_state, url)
                    # attach published_at if available
                    published_at_val = None
                    if a.get('published_at'):
                        try:
                            published_at_val = _parse_date_from_iso(a.get('published_at'))
                        except Exception:
                            published_at_val = None
                    n = News(title=a.get('title') or 'No title', content=a.get('text') or '', state=detected_state, url=url, published_at=published_at_val)
                    db.session.add(n)
                    added += 1
                try:
                    db.session.commit()
                    logging.info('Persisted %d articles to DB', added)
                except Exception:
                    db.session.rollback()
                    logging.exception('Failed to commit articles to DB')
        except Exception:
            logging.exception('DB persistence failed')

    return results


def parse_args():
    p = argparse.ArgumentParser(description='Crawl politics sources and extract article text')
    p.add_argument('--source', help='Name of source to crawl (e.g. "Punch"). If omitted, crawl all sources')
    p.add_argument('--max', type=int, default=5, help='Max articles per source')
    p.add_argument('--delay', type=float, default=1.0, help='Delay between article requests')
    p.add_argument('--persist', action='store_true', help='Persist crawled articles to .cache/*.json')
    p.add_argument('--persist-db', action='store_true', help='Persist crawled articles into the app DB (News table)')
    p.add_argument('--since', help='Only include articles published on/after this date (YYYY-MM-DD)')
    p.add_argument('--out-csv', help='Write crawled articles to CSV file (path). Appends if file exists')
    return p.parse_args()


if __name__ == '__main__':
    args = parse_args()
    sources = POLITICS_SOURCES
    if args.source:
        key = args.source
        if key not in sources:
            print('Unknown source. Use one of:')
            for k in sources:
                print(' -', k)
            raise SystemExit(2)
        sources = {key: sources[key]}

    all_results = []
    # parse since argument into a date if provided
    since_date = None
    if getattr(args, 'since', None):
        try:
            since_date = datetime.strptime(args.since, '%Y-%m-%d').date()
        except Exception:
            print('Invalid --since date format. Use YYYY-MM-DD')
            raise SystemExit(2)

    for name, url in sources.items():
        res = crawl_source(name, url, max_per_source=args.max, delay=args.delay, persist=args.persist, persist_db=args.persist_db, since=since_date)
        all_results.extend(res)

    # Optionally write all results to CSV for later DB import
    if getattr(args, 'out_csv', None):
        out_path = args.out_csv
        write_header = not os.path.exists(out_path)
        try:
            with open(out_path, 'a', encoding='utf-8', newline='') as csvfh:
                fieldnames = ['source', 'url', 'title', 'text', 'published_at', 'state_inferred']
                writer = csv.DictWriter(csvfh, fieldnames=fieldnames, quoting=csv.QUOTE_ALL)
                if write_header:
                    writer.writeheader()
                for a in all_results:
                    title = a.get('title')
                    text = a.get('text')
                    detected_state = infer_state_from_text(title, text)
                    writer.writerow({
                        'source': a.get('source'),
                        'url': a.get('url'),
                        'title': title,
                        'text': text,
                        'published_at': a.get('published_at'),
                        'state_inferred': detected_state
                    })
            logging.info('Wrote %d articles to CSV %s', len(all_results), out_path)
        except Exception:
            logging.exception('Failed to write CSV %s', out_path)

    print(f'Crawled {len(all_results)} articles total')
