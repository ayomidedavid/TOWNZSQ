import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'supersecretkey')
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        'DATABASE_URL',
        'mysql+pymysql://root:@localhost/townzsq_db'
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # News API configuration
    NEWS_API_PROVIDER = os.environ.get('NEWS_API_PROVIDER', 'gnews')
    NEWS_API_KEY = os.environ.get('NEWS_API_KEY')
    # Optional provider-specific base URL (useful for newsapi.ai or custom endpoints)
    NEWS_API_URL = os.environ.get('NEWS_API_URL')
    NEWS_API_MAX_RESULTS = int(os.environ.get('NEWS_API_MAX_RESULTS', '10'))
    # Caching and persistence for news fetcher
    NEWS_API_CACHE_TTL = int(os.environ.get('NEWS_API_CACHE_TTL', '300'))  # seconds
    NEWS_API_PERSIST = os.environ.get('NEWS_API_PERSIST', '0') in ('1', 'true', 'True')
