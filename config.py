import os
import secrets

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _load_or_create_secret_key():
    """Load SECRET_KEY from env or a local gitignored .secret_key file."""
    env_key = os.environ.get('SECRET_KEY')
    if env_key:
        return env_key

    db_env = os.environ.get('SMART_RESTAURANT_DB')
    key_dir = os.path.dirname(os.path.abspath(db_env)) if db_env else BASE_DIR
    key_path = os.path.join(key_dir, '.secret_key')

    if os.path.exists(key_path):
        with open(key_path, 'r', encoding='utf-8') as f:
            val = f.read().strip()
            if val:
                return val

    new_key = secrets.token_hex(32)
    os.makedirs(key_dir, exist_ok=True)
    with open(key_path, 'w', encoding='utf-8') as f:
        f.write(new_key)
    return new_key


class Config:
    SECRET_KEY = _load_or_create_secret_key()
    DB_PATH = os.environ.get('SMART_RESTAURANT_DB') or os.path.join(BASE_DIR, 'smart_restaurant.db')
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
