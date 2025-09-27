
import sys, os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import requests
from dotenv import load_dotenv
from flask_app.models import db, News
from flask_app.app import app
import json
from datetime import datetime
import logging

load_dotenv()
API_KEY = os.getenv('GNEWS_API_KEY')
print(f"[DEBUG] GNEWS_API_KEY: {API_KEY}")
logging.info(f"[DEBUG] GNEWS_API_KEY: {API_KEY}")

# Setup logging
logging.basicConfig(
    filename='gnews_crawler.log',
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(message)s'
)

NIGERIAN_STATES = [
    'Abia', 'Adamawa', 'Akwa Ibom', 'Anambra', 'Bauchi', 'Bayelsa', 'Benue', 'Borno', 'Cross River',
    'Delta', 'Ebonyi', 'Edo', 'Ekiti', 'Enugu', 'Gombe', 'Imo', 'Jigawa', 'Kaduna', 'Kano', 'Katsina',
    'Kebbi', 'Kogi', 'Kwara', 'Lagos', 'Nasarawa', 'Niger', 'Ogun', 'Ondo', 'Osun', 'Oyo', 'Plateau',
    'Rivers', 'Sokoto', 'Taraba', 'Yobe', 'Zamfara', 'FCT'
]

CYCLE_STATE_FILE = 'gnews_state_cycle.json'

# Helper to load and save cycle state

def load_cycle_state():
    try:
        with open(CYCLE_STATE_FILE, 'r') as f:
            data = json.load(f)
            if data.get('date') == datetime.now().strftime('%Y-%m-%d'):
                return data.get('index', 0)
            else:
                return 0
    except Exception:
        return 0

def save_cycle_state(index):
    with open(CYCLE_STATE_FILE, 'w') as f:
        json.dump({'date': datetime.now().strftime('%Y-%m-%d'), 'index': index}, f)

def fetch_and_store_gnews(state, api_key):
    url = f'https://gnews.io/api/v4/search?q={state}+politics&lang=en&country=ng&max=1&token={api_key}'
    print(f"[DEBUG] Fetching URL: {url}")
    logging.info(f"[DEBUG] Fetching URL: {url}")
    response = requests.get(url)
    print(f"[DEBUG] Response status: {response.status_code}")
    logging.info(f"[DEBUG] Response status: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"[DEBUG] Response JSON: {json.dumps(data)[:500]}")
        logging.info(f"[DEBUG] Response JSON: {json.dumps(data)[:500]}")
        articles = data.get('articles', [])
        print(f"[DEBUG] Articles found: {len(articles)}")
        logging.info(f"[DEBUG] Articles found: {len(articles)}")
        with app.app_context():
            for article in articles:
                print(f"[DEBUG] Article: {article}")
                if News.query.filter_by(url=article['url']).first():
                    logging.info(f"Duplicate news for {state}: {article['url']}")
                    print(f"[DEBUG] Duplicate news for {state}: {article['url']}")
                    continue
                news_item = News(
                    title=article['title'],
                    content=article['content'],
                    state=state,
                    url=article['url'],
                    published_at=article['publishedAt']
                )
                db.session.add(news_item)
                logging.info(f"Added news for {state}: {article['title']} ({article['url']})")
                print(f"[DEBUG] Added news for {state}: {article['title']} ({article['url']})")
            db.session.commit()
            logging.info(f"Committed {len(articles)} articles for {state}")
            print(f"[DEBUG] Committed {len(articles)} articles for {state}")
    else:
        logging.error(f"Failed to fetch news for {state}: {response.status_code}")
        print(f"Failed to fetch news for {state}: {response.status_code}")

def fetch_news_cycle(api_key, max_requests=100):
    start_index = load_cycle_state()
    count = 0
    total_states = len(NIGERIAN_STATES)
    i = start_index
    while count < max_requests:
        state = NIGERIAN_STATES[i % total_states]
        logging.info(f"Fetching news for {state}...")
        fetch_and_store_gnews(state, api_key)
        count += 1
        i += 1
        save_cycle_state(i % total_states)
    # Reset cycle state if a full loop is completed
    if (i % total_states) == 0:
        save_cycle_state(0)

# Example usage:
# fetch_news_cycle(API_KEY, max_requests=100)
