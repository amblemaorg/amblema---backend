# /instance/config.py

import os
from datetime import timedelta


def _normalize_origin(origin):
    if not origin:
        return None
    cleaned = origin.strip().rstrip('/')
    return cleaned or None


def parse_cors_origins(value, default='*'):
    """Convierte CORS_ORIGINS (lista separada por comas) en formato Flask-Cors."""
    if not value:
        return default
    items = []
    for raw in value.split(','):
        cleaned = _normalize_origin(raw)
        if cleaned and cleaned not in items:
            items.append(cleaned)
    if not items:
        return default
    if items == ['*']:
        return '*'
    return items


def _default_production_cors_origins():
    origins = [
        'https://amblema.org',
        'https://www.amblema.org',
        'https://backoffice.amblema.org',
        'https://vademecum.amblema.org',
    ]
    for env_name in ('WEB_URL', 'VADEMECUM_WEB_URL'):
        candidate = _normalize_origin(os.getenv(env_name))
        if candidate and candidate not in origins:
            origins.append(candidate)
    return origins


class Config:
    """Parent configuration class."""
    DEBUG = False
    CSRF_ENABLED = True
    CORS_ORIGINS = parse_cors_origins(os.getenv('CORS_ORIGINS'), '*')
    MONGODB_SETTINGS = {
        'host': os.getenv('DB_URL')
    }
    SECRET_KEY = os.getenv('JWT_SECRET_KEY')
    SERVER_URL = os.getenv('SERVER_URL')  # for image url
    WEB_URL = os.getenv('WEB_URL')
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(days=1)
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=15)
    JWT_TOKEN_LOCATION = ['headers']
    JWT_IDENTITY_CLAIM = 'identity'
    JWT_COOKIE_SECURE = False
    JWT_COOKIE_CSRF_PROTECT = False
    SMTP_USERNAME = os.getenv('SMTP_USERNAME')
    SMTP_PASSWORD = os.getenv('SMTP_PASSWORD')
    SMTP_FROM = os.getenv('SMTP_FROM')
    SMTP_HOST = os.getenv('SMTP_HOST')
    SMTP_PORT = os.getenv('SMTP_PORT')
    GMAIL_CLIENT_ID = os.getenv('GMAIL_CLIENT_ID')
    GMAIL_CLIENT_SECRET = os.getenv('GMAIL_CLIENT_SECRET')
    GMAIL_REFRESH_TOKEN = os.getenv('GMAIL_REFRESH_TOKEN')
    GMAIL_FROM = os.getenv('GMAIL_FROM')
    GMAIL_FROM_NAME = os.getenv('GMAIL_FROM_NAME')
    # Vademécum: secreto propio para los tokens de docente (distinto de JWT_SECRET_KEY),
    # URL de la web docente para los enlaces de los correos y reCAPTCHA (opcional).
    VADEMECUM_JWT_SECRET_KEY = os.getenv('VADEMECUM_JWT_SECRET_KEY')
    VADEMECUM_WEB_URL = os.getenv('VADEMECUM_WEB_URL', 'https://vademecum.amblema.org')
    RECAPTCHA_SECRET_KEY = os.getenv('RECAPTCHA_SECRET_KEY') or None
    RECAPTCHA_MIN_SCORE = float(os.getenv('RECAPTCHA_MIN_SCORE') or '0.5')
    # Volumen persistente de PDF e imágenes de fichas. Nunca dentro de /resources: se sirve
    # público y las fichas se saltarían la regla de acceso. Por defecto, storage/vademecum
    # del proyecto (fuera de git); en producción, el volumen de INF-01 por variable.
    VADEMECUM_STORAGE_PATH = os.getenv(
        'VADEMECUM_STORAGE_PATH',
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                     'storage', 'vademecum'))
    # Tamaño máximo del PDF de una ficha subido desde el backoffice
    VADEMECUM_MAX_UPLOAD_MB = os.getenv('VADEMECUM_MAX_UPLOAD_MB', '100')
    # Compresión de fichas con Ghostscript: binario (por defecto `gs` del PATH), ajuste
    # (/ebook; /printer si la impresión real lo pide) y tiempo máximo por ficha en segundos
    VADEMECUM_GHOSTSCRIPT = os.getenv('VADEMECUM_GHOSTSCRIPT')
    VADEMECUM_GHOSTSCRIPT_PRESET = os.getenv('VADEMECUM_GHOSTSCRIPT_PRESET', '/ebook')
    VADEMECUM_GHOSTSCRIPT_TIMEOUT = os.getenv('VADEMECUM_GHOSTSCRIPT_TIMEOUT', '300')


class TestingConfig(Config):
    """Configurations for Testing, with a separate test database."""
    # La base debe terminar en este sufijo: create_app y los tearDown lo verifican
    # antes de escribir o borrar, para no tocar nunca amblema / amblema_qa.
    TESTING_DB_SUFFIX = '_testing'
    TESTING = True
    DEBUG = True
    ENV = 'development'
    WEB_URL = os.getenv('WEB_URL') or 'http://localhost:2005'
    MONGODB_SETTINGS = {
        'host': os.getenv('TESTING_DB_URL')
    }
    VADEMECUM_JWT_SECRET_KEY = 'vademecum-testing-secret'
    VADEMECUM_WEB_URL = 'https://vademecum.test'
    RECAPTCHA_SECRET_KEY = None
    # Cada prueba usa su carpeta temporal; nunca el almacenamiento del proyecto
    VADEMECUM_STORAGE_PATH = None


class DevelopmentConfig(Config):
    """Configurations for Development."""
    DEBUG = True
    ENV = 'development'
    WEB_URL = os.getenv('WEB_URL') or 'http://localhost:2005'
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(days=1)


class QaConfig(Config):
    """Configurations for QA."""
    DEBUG = False


class StagingConfig(Config):
    """Configurations for Staging."""
    DEBUG = False


class ProductionConfig(Config):
    """Configurations for Production."""
    DEBUG = False
    TESTING = False
    JWT_COOKIE_SECURE = True
    WEB_URL = os.getenv('WEB_URL') or 'https://amblema.org'
    CORS_ORIGINS = parse_cors_origins(
        os.getenv('CORS_ORIGINS'),
        _default_production_cors_origins()
    )


class SupportConfig(Config):
    """Configurations for Support."""
    DEBUG = False

app_config = {
    'testing': TestingConfig,
    'development': DevelopmentConfig,
    'qa': QaConfig,
    'staging': StagingConfig,
    'support': SupportConfig,
    'production': ProductionConfig,
}


def testing_database_name(host):
    """Nombre de la base de una URL mongodb:// (sin credenciales ni opciones)."""
    if not host:
        return None
    path = host.split('://', 1)[-1].split('/', 1)
    if len(path) < 2:
        return None
    return path[1].split('?', 1)[0] or None


def assert_testing_database(host):
    """Falla si la configuración de pruebas no apunta a una base *_testing."""
    name = testing_database_name(host)
    if not name or not name.endswith(TestingConfig.TESTING_DB_SUFFIX):
        raise RuntimeError(
            f"TESTING_DB_URL debe apuntar a una base que termine en '{TestingConfig.TESTING_DB_SUFFIX}' (actual: {name})")
    return name
