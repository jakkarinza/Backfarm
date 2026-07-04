import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(path):
    if not path.exists():
        return
    for line in path.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, _, value = line.partition('=')
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv(BASE_DIR / '.env')

JWT_SECRET = os.environ.get('JWT_SECRET', 'dev-only-insecure-default-secret-change-me-in-.env-32bytes+')
SESSION_TTL_HOURS = int(os.environ.get('SESSION_TTL_HOURS', '12'))

STORE_BACKEND = os.environ.get('STORE_BACKEND', 'mock')  # 'mock' | 'sheets'

GOOGLE_SHEET_ID = os.environ.get('GOOGLE_SHEET_ID', '')
GOOGLE_CREDENTIALS_PATH = os.environ.get('GOOGLE_CREDENTIALS_PATH', str(BASE_DIR / 'credentials.json'))
# Alternative: paste the entire credentials.json content as this env var (for cloud deployments
# where committing the file is not possible). Takes precedence over GOOGLE_CREDENTIALS_PATH.
GOOGLE_CREDENTIALS_JSON = os.environ.get('GOOGLE_CREDENTIALS_JSON', '')

# Cloudinary (free tier: 25GB storage). When set, photos are uploaded to Cloudinary
# instead of the local uploads/ directory, so they survive redeploys.
# Get CLOUDINARY_URL from cloudinary.com → Dashboard → "API Environment variable".
CLOUDINARY_URL = os.environ.get('CLOUDINARY_URL', '')

SHEETS_CACHE_TTL_SECONDS = float(os.environ.get('SHEETS_CACHE_TTL_SECONDS', '4'))
TZ_OFFSET_HOURS = int(os.environ.get('TZ_OFFSET_HOURS', '7'))  # UTC+7 for Thailand
SHEETS_WRITE_RETRY = int(os.environ.get('SHEETS_WRITE_RETRY', '3'))

PORT = int(os.environ.get('PORT', '3001'))
HOST = os.environ.get('HOST', '0.0.0.0')

DEFAULT_OWNER_PIN = os.environ.get('DEFAULT_OWNER_PIN', '0000')
DEFAULT_WORKER_PIN = os.environ.get('DEFAULT_WORKER_PIN', '1234')
