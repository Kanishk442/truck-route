import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DEBUG = os.getenv("DEBUG") == "1"
SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-key")
ALLOWED_HOSTS = os.getenv("ALLOWED_HOSTS", "*").split(",")
ROOT_URLCONF = "urls"
INSTALLED_APPS = []
DATABASES = {}
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.gzip.GZipMiddleware",
]
# The built React app is served from the same origin.
WHITENOISE_ROOT = BASE_DIR.parent / "frontend" / "dist"
WHITENOISE_INDEX_FILE = True

SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'
