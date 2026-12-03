"""
Django settings for artspace_project project.
Configuración endurecida con seguridad SSL/TLS (HTTPS), separación de capas,
manejo seguro de secretos mediante variables de entorno y soporte para despliegue en Render.
"""

from pathlib import Path
import os

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / '.env', override=True)
except ImportError:
    pass

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# ==============================================================================
# SEGURIDAD BASE Y DETECCIÓN DE ENTORNO (LOCAL vs PRODUCCIÓN / RENDER)
# ==============================================================================
SECRET_KEY = os.getenv('SECRET_KEY', 'dev-only-artspace-fallback-change-in-production-2026!')

# En Render la variable de entorno RENDER=true está presente automáticamente
IS_RENDER = os.getenv('RENDER', '').lower() in ('true', '1', 'yes')
DEBUG = os.getenv('DEBUG', 'False' if IS_RENDER else 'True').lower() in ('true', '1', 'yes')

_raw_hosts = os.getenv('ALLOWED_HOSTS', '127.0.0.1,localhost,.onrender.com')
ALLOWED_HOSTS = [h.strip() for h in _raw_hosts.split(',') if h.strip()]
if DEBUG and 'testserver' not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append('testserver')
RENDER_EXTERNAL_HOSTNAME = os.getenv('RENDER_EXTERNAL_HOSTNAME')
if RENDER_EXTERNAL_HOSTNAME and RENDER_EXTERNAL_HOSTNAME not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(RENDER_EXTERNAL_HOSTNAME)

_raw_csrf = os.getenv(
    'CSRF_TRUSTED_ORIGINS',
    'http://127.0.0.1:8000,http://localhost:8000,https://*.onrender.com'
)
CSRF_TRUSTED_ORIGINS = [o.strip() for o in _raw_csrf.split(',') if o.strip()]
if RENDER_EXTERNAL_HOSTNAME:
    render_origin = f"https://{RENDER_EXTERNAL_HOSTNAME}"
    if render_origin not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append(render_origin)

# ==============================================================================
# APLICACIONES Y MIDDLEWARE (CON WHITENOISE PARA ARCHIVOS ESTÁTICOS EN LA NUBE)
# ==============================================================================
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'gallery',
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
]

ROOT_URLCONF = 'artspace_project.urls'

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

WSGI_APPLICATION = 'artspace_project.wsgi.application'

# ==============================================================================
# CAPA DE DATOS (SQLITE EN PROTOTIPO / SOPORTE DATABASE_URL)
# ==============================================================================
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

# ==============================================================================
# VALIDACIÓN DE CONTRASEÑAS Y SEGURIDAD DE SESIONES
# ==============================================================================
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# Cookies y Cabeceras de Seguridad
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SAMESITE = 'Lax'
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'

# Mecanismos SSL/TLS (HTTPS) activos automáticamente en Producción / Render
if not DEBUG or IS_RENDER:
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True

# ==============================================================================
# INTERNACIONALIZACIÓN
# ==============================================================================
LANGUAGE_CODE = 'es-mx'
TIME_ZONE = 'America/Mexico_City'
USE_I18N = True
USE_TZ = True

# ==============================================================================
# ARCHIVOS ESTÁTICOS Y MULTIMEDIA (WHITENOISE)
# ==============================================================================
STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage",
    },
}

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

MAILERS = {
    'default': {
        'BACKEND': 'django.core.mail.backends.console.EmailBackend',
    },
}

# ==============================================================================
# PASARELA DE PAGO: MERCADO PAGO (ENTORNO SANDBOX / PRUEBAS)
# Todas las credenciales se leen estrictamente desde variables de entorno (.env / Render)
# ==============================================================================
MP_PUBLIC_KEY = os.getenv('MP_PUBLIC_KEY', '')
MP_ACCESS_TOKEN = os.getenv('MP_ACCESS_TOKEN', '')
MP_SANDBOX_MODE = os.getenv('MP_SANDBOX_MODE', 'True').lower() in ('true', '1', 'yes')

# ==============================================================================
# INTEGRACIÓN EXTERNA: CRM (HUBSPOT), SCM (ZOHO) Y ERP (ODOO)
# Sin secretos hardcodeados en código fuente; cargados desde .env / Render
# ==============================================================================
HUBSPOT_ACCESS_TOKEN = os.getenv('HUBSPOT_ACCESS_TOKEN', '')
HUBSPOT_PORTAL_ID = os.getenv('HUBSPOT_PORTAL_ID', '')

ZOHO_INVENTORY_ORG_ID = os.getenv('ZOHO_INVENTORY_ORG_ID', '')
ZOHO_INVENTORY_API_KEY = os.getenv('ZOHO_INVENTORY_API_KEY', '')

ODOO_URL = os.getenv('ODOO_URL', '')
ODOO_DB = os.getenv('ODOO_DB', '')
ODOO_USERNAME = os.getenv('ODOO_USERNAME', '')
ODOO_API_KEY = os.getenv('ODOO_API_KEY', '')

# SAT CFDI 4.0 & Logística Courier DHL
DHL_EXPRESS_API_KEY = os.getenv('DHL_EXPRESS_API_KEY', 'DHL_SANDBOX_KEY_2026')
SAT_PAC_USER = os.getenv('SAT_PAC_USER', 'PAC_DEMO_ITA')
SAT_PAC_PASSWORD = os.getenv('SAT_PAC_PASSWORD', 'PAC_PASS_2026')
BANXICO_STP_CLABE = os.getenv('BANXICO_STP_CLABE', '646180123456789012')
