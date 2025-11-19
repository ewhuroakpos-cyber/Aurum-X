from django.apps import AppConfig


class TransactionsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'transactions'
    verbose_name = 'Transactions'

    def ready(self):
        # Import signals to ensure post_save handlers are registered
        try:
            from . import signals  # noqa: F401
        except Exception:
            pass


