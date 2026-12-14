"""
Configuración del proyecto TalentoLink.

Plataforma web para la gestión y automatización de hojas de vida en las pymes.
Corporación Universitaria Iberoamericana - Análisis y diseño de sistemas.

La configuración se concentra en este módulo para que el despliegue solo
dependa de variables de entorno (buena práctica de los doce factores).
"""

from pathlib import Path
import os

# Carpeta raíz del proyecto (donde está manage.py)
BASE_DIR = Path(__file__).resolve().parent.parent

# --------------------------------------------------------------------------
# Seguridad
# --------------------------------------------------------------------------
SECRET_KEY = os.environ.get(
    "TALENTOLINK_SECRET_KEY",
    "clave-solo-para-desarrollo-cambiela-en-produccion",
)
DEBUG = os.environ.get("TALENTOLINK_DEBUG", "1") == "1"
ALLOWED_HOSTS = os.environ.get(
    "TALENTOLINK_HOSTS", "localhost,127.0.0.1,[::1]", 
).split(",")

# --------------------------------------------------------------------------
# Aplicaciones
# --------------------------------------------------------------------------
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    # Aplicaciones propias de TalentoLink
    "nucleo",
    "cuentas",
    "vacantes",
    "postulaciones",
    "reportes",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "plantillas"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "cuentas.context_processors.datos_empresa",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# --------------------------------------------------------------------------
# Base de datos
# --------------------------------------------------------------------------
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

# --------------------------------------------------------------------------
# Autenticación (RNF02 - riesgo R1)
# --------------------------------------------------------------------------
AUTH_USER_MODEL = "cuentas.Usuario"
AUTHENTICATION_BACKENDS = ["cuentas.backends.BackendCorreo"]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
     "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
    {"NAME": "cuentas.validadores.ValidadorLetrasYNumeros"},
]

# Django usa PBKDF2-SHA256 con sal aleatoria por contraseña
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
]

LOGIN_URL = "cuentas:ingresar"
LOGIN_REDIRECT_URL = "cuentas:panel"
LOGOUT_REDIRECT_URL = "portal:inicio"

# Cierre de sesión tras 30 minutos de inactividad (RNF02)
SESSION_COOKIE_AGE = 30 * 60
SESSION_SAVE_EVERY_REQUEST = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = False
CSRF_COOKIE_HTTPONLY = False
SESSION_COOKIE_HTTPONLY = True
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_BROWSER_XSS_FILTER = True

# --------------------------------------------------------------------------
# Internacionalización
# --------------------------------------------------------------------------
LANGUAGE_CODE = "es-co"
TIME_ZONE = "America/Bogota"
USE_I18N = True
USE_TZ = True

# --------------------------------------------------------------------------
# Archivos estáticos y hojas de vida
# --------------------------------------------------------------------------
STATIC_URL = "estaticos/"
STATICFILES_DIRS = [BASE_DIR / "estaticos"]
STATIC_ROOT = BASE_DIR / "estaticos_recolectados"

MEDIA_URL = "medios/"
MEDIA_ROOT = BASE_DIR / "medios"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --------------------------------------------------------------------------
# Correo (RF12). En desarrollo se imprime en consola; en producción se
# configura un servicio transaccional con variables de entorno.
# --------------------------------------------------------------------------
EMAIL_BACKEND = os.environ.get(
    "TALENTOLINK_EMAIL_BACKEND",
    "django.core.mail.backends.console.EmailBackend",
)
EMAIL_HOST = os.environ.get("TALENTOLINK_EMAIL_HOST", "")
EMAIL_PORT = int(os.environ.get("TALENTOLINK_EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.environ.get("TALENTOLINK_EMAIL_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("TALENTOLINK_EMAIL_PASSWORD", "")
EMAIL_USE_TLS = True
DEFAULT_FROM_EMAIL = os.environ.get(
    "TALENTOLINK_EMAIL_FROM", "notificaciones@talentolink.co"
)

# --------------------------------------------------------------------------
# Reglas de negocio configurables de TalentoLink
# --------------------------------------------------------------------------
TL_MAX_HOJA_VIDA_MB = 2                 # RF06 / RNF03
TL_EXTENSIONES_HOJA_VIDA = [".pdf"]     # RNF03
TL_POLITICA_VERSION = "1.0"             # RF07 / RNF04
TL_MAX_INTENTOS_INGRESO = 5             # RNF02
TL_MINUTOS_BLOQUEO = 15                 # RNF02
TL_TAMANO_PAGINA = 20                   # paginación de la bandeja

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"consola": {"class": "logging.StreamHandler"}},
    "loggers": {
        "talentolink": {"handlers": ["consola"], "level": "INFO"},
    },
}
