"""
Configuración de Django — Sazón Cloud (un solo negocio).

Las claves y valores sensibles se leen del archivo .env (nunca en el código).
"""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / '.env')


def env_bool(name, default=False):
    return os.getenv(name, str(default)).strip().lower() in ('1', 'true', 'yes', 'si', 'sí')


def env_list(name, default=''):
    return [item.strip() for item in os.getenv(name, default).split(',') if item.strip()]


# --- Seguridad ---------------------------------------------------------------
SECRET_KEY = os.environ['SECRET_KEY']
DEBUG = env_bool('DEBUG', False)
ALLOWED_HOSTS = env_list('ALLOWED_HOSTS', 'localhost,127.0.0.1')
CSRF_TRUSTED_ORIGINS = env_list('CSRF_TRUSTED_ORIGINS')


# --- Aplicaciones ------------------------------------------------------------
DJANGO_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
]

# Módulos del sistema (cada uno es una app dentro de apps/)
LOCAL_APPS = [
    'apps.usuarios',
    'apps.venta_directa',
    'apps.mesas',
    'apps.productos',
    'apps.inventario',
    'apps.ventas',
    'apps.proveedores',
    'apps.gastos',
    'apps.reportes',
    'apps.configuracion',
]

# apps.servidor va primero para que su runserver reemplace al de Django
INSTALLED_APPS = ['apps.servidor'] + DJANGO_APPS + LOCAL_APPS

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.locale.LocaleMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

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
                'apps.usuarios.context_processors.comedor',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'


# --- Base de datos -----------------------------------------------------------
# DB_ENGINE=mysql usa los datos DB_* del .env; si no, el archivo SQLite local.
if os.getenv('DB_ENGINE', 'sqlite').strip().lower() == 'mysql':
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.mysql',
            'NAME': os.environ['DB_NAME'],
            'USER': os.environ['DB_USER'],
            'PASSWORD': os.getenv('DB_PASSWORD', ''),
            'HOST': os.getenv('DB_HOST', 'localhost'),
            'PORT': os.getenv('DB_PORT', '3306'),
            'CONN_MAX_AGE': 600,  # reutilizar la conexión: abrir una nueva con el hosting tarda ~0.5 s
            'CONN_HEALTH_CHECKS': True,  # si el hosting la cortó, se abre otra sola en vez de dar error
            'OPTIONS': {
                'charset': 'utf8mb4',  # acentos, ñ y emojis
                'init_command': "SET sql_mode='STRICT_TRANS_TABLES'",
            },
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / os.getenv('SQLITE_NAME', 'db.sqlite3'),
        }
    }


# --- Contraseñas -------------------------------------------------------------
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]


# --- Idioma y zona horaria ---------------------------------------------------
LANGUAGE_CODE = 'es'
TIME_ZONE = os.getenv('TIME_ZONE', 'America/Santo_Domingo')
USE_I18N = True
USE_TZ = True


# --- Archivos estáticos y subidos --------------------------------------------
STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'

MEDIA_URL = 'media/'
MEDIA_ROOT = BASE_DIR / 'media'


# --- Login -------------------------------------------------------------------
SESSION_ENGINE = 'django.contrib.sessions.backends.cached_db'  # la sesión se lee de memoria: una consulta menos por página
SESSION_COOKIE_NAME = 'comedor_sesion'  # para no mezclarse con otro sistema en el mismo equipo
LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'venta_directa:inicio'
LOGOUT_REDIRECT_URL = 'login'

# --- Negocio -----------------------------------------------------------------
# Solo son los valores iniciales: después el administrador los cambia en la pantalla Configuración
# (nombre, dirección, propina, ITBIS y textos del recibo).
NEGOCIO_NOMBRE = os.getenv('NEGOCIO_NOMBRE', 'Mi comedor')
NEGOCIO_DIRECCION = os.getenv('NEGOCIO_DIRECCION', '')

# --- Catálogo de Productos (fotos y nombres listos). Vacío = no se usa -------
CATALOGO_URL = os.getenv('CATALOGO_URL', '').strip().rstrip('/')
CATALOGO_API_KEY = os.getenv('CATALOGO_API_KEY', '').strip()

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
