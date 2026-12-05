from .settings_base import *

import logging

# --- CONFIGURATION DÉVELOPPEMENT NAVIGATEUR (v7.1) ---
DEBUG = env.bool('DEBUG', default=True)

# --- SYNCHRONISATION DES CHEMINS (v22.1) ---
# Note: HubPrefixMiddleware nettoie déjà request.path_info lorsque ETHER_APP_PREFIX est défini.
# On ne définit pas FORCE_SCRIPT_NAME afin que WhiteNoise serve toujours /static/* sans erreur 404.
FORCE_SCRIPT_NAME = None

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
        # 'rest_framework.authentication.SessionAuthentication', # <--- DÉSACTIVÉ pour le Hub (v20.1)
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    ),
}

# ORDRE CRITIQUE : JWTMiddleware injecte request.user, EstablishmentMiddleware injecte
# request.establishment_id, et LicenseMiddleware dépend des DEUX.
# => JWT et Establishment DOIVENT précéder License. Ne pas réordonner sans lancer les tests.
MIDDLEWARE = [
    'django.middleware.gzip.GZipMiddleware',
    'apps.core.middleware.HubPrefixMiddleware.HubPrefixMiddleware', # <--- NETTOYEUR PRÉFIXE (v23.2)
    'corsheaders.middleware.CorsMiddleware', 
    'apps.core.middleware.PayloadShieldMiddleware', # <--- BOUCLIER MASQUAGE INSPECTEUR (DevSecOps-Optimus)
    'apps.core.middleware.HubHandshakeMiddleware.HubHandshakeMiddleware', # <--- BOUCLIER HUB (v17.5)
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'apps.core.middleware.JWTMiddleware',
    'apps.core.middleware.EstablishmentMiddleware',
    'apps.core.middleware.LicenseMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

# --- RÉGLAGES CORS ---
CORS_ALLOW_ALL_ORIGINS = env.bool('CORS_ALLOW_ALL_ORIGINS', default=DEBUG)
CORS_ALLOW_CREDENTIALS = True

from corsheaders.defaults import default_headers
CORS_ALLOW_HEADERS = list(default_headers) + [
    'x-establishment-id',
    'x-hub-launch-token',
    'x-hub-api-key',
    'x-payload-shield',
    'X-Hub-Session-Token', # <--- AJOUTÉ pour le confort Dev (v9.1)
]
CORS_EXPOSE_HEADERS = ['Content-Type', 'X-CSRFToken', 'X-Payload-Shield']

# CSRF standard pour le développement et l'intégration Hub Tauri
CSRF_TRUSTED_ORIGINS = [
    "http://localhost:1420", # Tauri Dev Host
    "http://127.0.0.1:1420",
    "tauri://localhost",     # Tauri Production Host
    "http://localhost:4200", # Angular Dev
    "http://127.0.0.1:4200",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
    "http://localhost:8080",
    "http://127.0.0.1:8080",
]

# On autorise l'intégration en iframe dans le Hub Tauri
CSRF_USE_SESSIONS = False 
X_FRAME_OPTIONS = 'ALLOWALL'

# --- CONFIGURATION PROXY SSL (v23.1) ---
# Nécessaire pour que Django accepte les requêtes venant d'un Nginx en HTTPS
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
USE_X_FORWARDED_HOST = True
USE_X_FORWARDED_PORT = True