
import sys, os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import time
from flask_app.gnews_crawler import fetch_news_cycle, API_KEY

def run_daily_crawler():
    while True:
        print("Starting daily GNews crawl...")
        fetch_news_cycle(API_KEY, max_requests=100)
        print("Crawl complete. Sleeping for 24 hours.")
        time.sleep(86400)  # Sleep for 24 hours

if __name__ == "__main__":
    run_daily_crawler()
