from django.core.mail.backends.smtp import EmailBackend as DjangoSMTPBackend
from django.core.mail.backends.console import EmailBackend as ConsoleBackend
from django.conf import settings
from django.db import connection


def _get_db_email_config():
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT enabled, host, port, use_tls, use_ssl, username, password, default_from_email "
                "FROM admin_dashboard_emailconfig ORDER BY id ASC LIMIT 1"
            )
            row = cursor.fetchone()
            if not row:
                return None
            return {
                'enabled': bool(row[0]),
                'host': row[1] or '',
                'port': int(row[2] or 0),
                'use_tls': bool(row[3]),
                'use_ssl': bool(row[4]),
                'username': row[5] or '',
                'password': row[6] or '',
                'default_from_email': row[7] or '',
            }
    except Exception:
        return None


class DatabaseEmailBackend(DjangoSMTPBackend):
    """SMTP backend that reads settings from the EmailConfig model."""

    def __init__(self, *args, **kwargs):
        cfg = _get_db_email_config()
        if cfg and cfg.get('enabled'):
            kwargs.setdefault('host', cfg['host'] or settings.EMAIL_HOST)
            kwargs.setdefault('port', cfg['port'] or settings.EMAIL_PORT)
            kwargs.setdefault('username', cfg['username'] or settings.EMAIL_HOST_USER)
            kwargs.setdefault('password', cfg['password'] or settings.EMAIL_HOST_PASSWORD)
            kwargs.setdefault('use_tls', cfg['use_tls'] if cfg['use_tls'] is not None else settings.EMAIL_USE_TLS)
            kwargs.setdefault('use_ssl', cfg['use_ssl'] if cfg['use_ssl'] is not None else settings.EMAIL_USE_SSL)
            if cfg.get('default_from_email'):
                settings.DEFAULT_FROM_EMAIL = cfg['default_from_email']
                settings.SERVER_EMAIL = cfg['default_from_email']
        super().__init__(*args, **kwargs)





