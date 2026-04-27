"""
Django settings for merge project.
Using Django 4.2 LTS with Waitress for LAN deployment.
"""

from pathlib import Path
import os
import secrets

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent


# ── Secret Key ───────────────────────────────────────────────────────────────
# Auto-generates a unique key on first run and saves it to .secret_key file.
# The same key is reused on every subsequent start — so sessions and cookies
# stay valid across server restarts.
# NEVER share or commit the .secret_key file.
SECRET_KEY_FILE = BASE_DIR / '.secret_key'
if SECRET_KEY_FILE.exists():
    SECRET_KEY = SECRET_KEY_FILE.read_text().strip()
else:
    SECRET_KEY = secrets.token_urlsafe(50)
    SECRET_KEY_FILE.write_text(SECRET_KEY)
# ─────────────────────────────────────────────────────────────────────────────


# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = False

# Allow all LAN hosts. To restrict, replace '*' with your server's LAN IP,
# e.g. ['192.168.1.100']
ALLOWED_HOSTS = ['*']


# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'mailapp',
    'template',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    # Inactivity timeout — must be AFTER SessionMiddleware and AuthenticationMiddleware
    'mailapp.middleware.SessionSecurityMiddleware',
]

ROOT_URLCONF = 'merge.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'merge.wsgi.application'


# Database
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

# ── Session Security ─────────────────────────────────────────────────────────
# Kill session when browser is closed
SESSION_EXPIRE_AT_BROWSER_CLOSE = True

# Expire session after 10 minutes of inactivity (in seconds)
# Must match IDLE_TIMEOUT_MS in base.js
SESSION_COOKIE_AGE = 60 * 10           

# Reset the 15-min timer on every authenticated request
SESSION_SAVE_EVERY_REQUEST = True

# Prevent JavaScript from reading the session cookie (XSS protection)
SESSION_COOKIE_HTTPONLY = True
# ─────────────────────────────────────────────────────────────────────────────

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# Internationalization
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Kolkata'
USE_I18N = True
USE_TZ = True

# Static files
STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'
STATICFILES_DIRS = []

LOGIN_REDIRECT_URL = 'dashboard'
LOGOUT_REDIRECT_URL = 'login'

MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')