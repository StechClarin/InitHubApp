import os
import sys
from pathlib import Path
import environ
from datetime import timedelta
from corsheaders.defaults import default_headers

# --- CRITICAL: Wrapper to prevent Errno 5 Input/output error on detached stdout/stderr ---
class SafeStream:
    def __init__(self, original_stream):
        self.original_stream = original_stream

    def write(self, data):
        try:
            if self.original_stream:
                self.original_stream.write(data)
        except Exception:
            pass

    def flush(self):
        try:
            if self.original_stream:
                self.original_stream.flush()
        except Exception:
            pass

    def __getattr__(self, attr):
        return getattr(self.original_stream, attr)

sys.stdout = SafeStream(sys.stdout)
sys.stderr = SafeStream(sys.stderr)

# --- CRITICAL: Enforce UTF-8 encoding globally ---
os.environ.setdefault('PYTHONIOENCODING', 'utf-8')
os.environ.setdefault('PYTHONDEFAULTENCODING', 'utf-8')

# Ensure sys.stdout/stderr use UTF-8
if sys.version_info >= (3, 7):
    try:
        if sys.stdout.original_stream and hasattr(sys.stdout.original_stream, 'reconfigure'):
            sys.stdout.original_stream.reconfigure(encoding='utf-8', errors='replace')
        if sys.stderr.original_stream and hasattr(sys.stderr.original_stream, 'reconfigure'):
            sys.stderr.original_stream.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

# Build paths inside the project
BASE_DIR = Path(__file__).resolve().parent.parent

# --- INDUSTRIAL PATHS DETECTIVE ---
def find_industrial_path(bundle_root, target_name):
    checks = [
        bundle_root / '_internal' / '_internal' / target_name,
        bundle_root / '_internal' / target_name,
        bundle_root / target_name
    ]
    for p in checks:
        if p.exists():
            return p
    return None

import sys
if getattr(sys, 'frozen', False):
    ROOT = Path(sys._MEIPASS)
    found_frontend = find_industrial_path(ROOT, 'frontend_build')
    FRONTEND_DIR = found_frontend if found_frontend else (ROOT / '_internal' / 'frontend_build')
    PROJECT_DATA_DIR = found_frontend.parent if found_frontend else (ROOT / '_internal')
else:
    candidate_frontend_build = BASE_DIR / 'frontend_build'
    candidate_angular_dist = BASE_DIR / 'frontend' / 'dist' / 'frontend'
    if candidate_frontend_build.exists():
        FRONTEND_DIR = candidate_frontend_build
    elif candidate_angular_dist.exists():
        candidate_angular_browser = candidate_angular_dist / 'browser'
        FRONTEND_DIR = candidate_angular_browser if candidate_angular_browser.exists() else candidate_angular_dist
    else:
        FRONTEND_DIR = candidate_frontend_build
    PROJECT_DATA_DIR = BASE_DIR

# --- Configuration de django-environ ---
env = environ.Env(DEBUG=(bool, False))
env_path = PROJECT_DATA_DIR / '.env'
if env_path.exists():
    environ.Env.read_env(str(env_path))

SECRET_KEY = env('SECRET_KEY', default='django-insecure-ethernanos-hub-local-secret-key-2026')
ALLOWED_HOSTS = env.list('ALLOWED_HOSTS', default=['*'])

# --- GEOSPATIAL DATABASE SUPPORT DETECTION ---
HAS_GDAL = False
try:
    from django.contrib.gis.gdal import GDAL_VERSION
    HAS_GDAL = True
except Exception:
    pass

# Application definition
ENABLE_WEBSOCKETS = env.bool('ENABLE_WEBSOCKETS', default=False)

INSTALLED_APPS = [
    *(['daphne'] if ENABLE_WEBSOCKETS else []),  # Chargé uniquement si les WebSockets sont actifs
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    'apps.core.apps.CoreConfig',
    'apps.profilmanagement.apps.ProfilmanagementConfig',
    'apps.documents.apps.DocumentsConfig',

    'rest_framework',
    'rest_framework_simplejwt',
    'corsheaders',
    'strawberry_django',
    *(['channels'] if ENABLE_WEBSOCKETS else []),
]

if HAS_GDAL:
    INSTALLED_APPS.append('django.contrib.gis')

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(days=1),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'ALGORITHM': 'HS256',
    'SIGNING_KEY': SECRET_KEY,
    'AUTH_HEADER_TYPES': ('Bearer',),
    'AUTH_HEADER_NAME': 'HTTP_AUTHORIZATION',
    'USER_ID_FIELD': 'id',
    'USER_ID_CLAIM': 'user_id',
}

ROOT_URLCONF = 'config.urls'

WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [
            os.path.normpath(str(FRONTEND_DIR)),
        ],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

# Setup DB engine dynamically depending on GDAL support.
# IMPORTANT : on NE force PAS 'engine=' dans env.db() : cela écraserait l'ENGINE
# dérivé de l'URL (une URL sqlite deviendrait postgres !). La promotion PostGIS
# est faite séparément ci-dessous, uniquement pour les vraies URLs postgres.
DATABASES = {
    'default': env.db('DATABASE_URL', default=f'sqlite:///{PROJECT_DATA_DIR / "db.sqlite3"}')
}

# Promotion PostGIS : si l'URL pointe vers PostgreSQL et que GDAL est présent.
if HAS_GDAL and DATABASES['default']['ENGINE'] == 'django.db.backends.postgresql':
    DATABASES['default']['ENGINE'] = 'django.contrib.gis.db.backends.postgis'

# Persistance des connexions DB en production (évite le handshake TCP/SSL à chaque requête)
if 'sqlite' not in DATABASES['default']['ENGINE']:
    DATABASES['default']['CONN_MAX_AGE'] = env.int('CONN_MAX_AGE', default=600)
    DATABASES['default']['CONN_HEALTH_CHECKS'] = True

# --- CACHE HYBRIDE RÉSILIENT (REDIS EXTERNE / HORS-PROD + FALLBACK LOCMEM) ---
# Par défaut en local (hors-prod), pointe sur le Redis local (127.0.0.1:6379/1).
# Si Redis est absent ou injoignable, `ResilientRedisCache` bascule automatiquement
# en mémoire vive (`LocMemCache`) via son Circuit-Breaker sans aucune erreur.
REDIS_URL = env.str('REDIS_URL', default='redis://127.0.0.1:6379/1')
if REDIS_URL:
    CACHES = {
        'default': {
            'BACKEND': 'apps.core.cache.ResilientRedisCache',
            'LOCATION': REDIS_URL,
            'TIMEOUT': env.int('CACHE_TTL', default=60),
        }
    }
else:
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
            'LOCATION': 'inithub-optimus-locmem',
            'TIMEOUT': env.int('CACHE_TTL', default=60),
            'OPTIONS': {
                'MAX_ENTRIES': 5000,
            },
        }
    }

# --- DJANGO CHANNELS (WEBSOCKETS) CHANNEL LAYERS ---
# Redis est utilisé pour Channels uniquement si ENABLE_WEBSOCKETS=True et REDIS_URL est actif.
if ENABLE_WEBSOCKETS and REDIS_URL:
    CHANNEL_LAYERS = {
        'default': {
            'BACKEND': 'channels_redis.core.RedisChannelLayer',
            'CONFIG': {
                'hosts': [REDIS_URL],
            },
        },
    }
else:
    CHANNEL_LAYERS = {
        'default': {
            'BACKEND': 'channels.layers.InMemoryChannelLayer',
        },
    }

# --- BOUCLIER D'OBFUSCATION RÉSEAU (MASQUAGE INSPECTEUR PROD) ---
PAYLOAD_SHIELD_SECRET = env.str('PAYLOAD_SHIELD_SECRET', default='inithub-optimus-shield-2026')

AUTH_PASSWORD_VALIDATORS = [
    { 'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator', },
    { 'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', },
    { 'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator', },
    { 'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator', },
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATIC_ROOT = env('STATIC_ROOT', default=os.path.normpath(str(FRONTEND_DIR)))
STATICFILES_DIRS = [
    PROJECT_DATA_DIR / 'apps' / 'core' / 'assets',
]
STATICFILES_STORAGE = 'whitenoise.storage.CompressedStaticFilesStorage'
WHITENOISE_INDEX_FILE = True
WHITENOISE_MAX_AGE = 31536000

MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.normpath(str(PROJECT_DATA_DIR / 'media'))

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
AUTH_USER_MODEL = 'profilmanagement.User' 

AUTHENTICATION_BACKENDS = [
    'apps.profilmanagement.backends.EmailOrUsernameModelBackend',
    'django.contrib.auth.backends.ModelBackend',
]


