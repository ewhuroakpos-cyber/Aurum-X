from django.core.management.base import BaseCommand
from transactions.models import Transaction
from django.db import transaction

class Command(BaseCommand):
    help = 'Find completed transactions without an application and attempt to apply them to portfolios'

    def handle(self, *args, **options):
        qs = Transaction.objects.filter(status='completed').filter(application__isnull=True)
        total = qs.count()
        self.stdout.write(f'Found {total} completed transactions without application')
        applied = 0
        with transaction.atomic():
            for tx in qs.select_related('investor'):
                try:
                    # Try to apply; apply_to_portfolio will create application if needed
                    tx.apply_to_portfolio(processed_by=None)
                    applied += 1
                except Exception as e:
                    self.stdout.write(f'Failed to apply {tx.id}: {e}')
        self.stdout.write(f'Applied {applied} transactions')
