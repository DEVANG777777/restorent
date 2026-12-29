import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'smart-restaurant-flask-secret-key-2026')
    DB_PATH = os.environ.get('SMART_RESTAURANT_DB') or os.path.join(BASE_DIR, 'smart_restaurant.db')
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
