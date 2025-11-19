from django.core.management.base import BaseCommand
from portfolios.models import Portfolio, PortfolioAllocation
from transactions.models import Transaction
from django.db.models import Sum
from transactions.services import get_current_price

class Command(BaseCommand):
    help = 'Diagnose portfolios for mismatches between portfolio totals and allocations.'

    def handle(self, *args, **options):
        self.stdout.write('Checking portfolios for inconsistencies...')
        issues = 0
        current_price = get_current_price()
        self.stdout.write(f'Current price used by service: {current_price}')
        for p in Portfolio.objects.prefetch_related('allocations').all():
            allocations = list(p.allocations.all())
            total_alloc_value = sum((a.current_value or 0) for a in allocations)
            total_alloc_amount = sum((a.amount or 0) for a in allocations)
            if (p.total_value_usd != total_alloc_value) or (p.total_holdings != total_alloc_amount):
                issues += 1
                self.stdout.write(f'Portfolio {p.id} ({p.investor.name}): portfolio_value={p.total_value_usd} alloc_value={total_alloc_value} portfolio_holdings={p.total_holdings} alloc_holdings={total_alloc_amount}')
                # Print allocation details
                for a in allocations:
                    self.stdout.write(f'  Allocation {a.id} vault={a.vault.name} amount={a.amount} avg_cost={a.average_cost_per_ounce} current_value={a.current_value}')
        
        completed_without_app = Transaction.objects.filter(status='completed', application__isnull=True).count()
        self.stdout.write(f'Completed transactions without application: {completed_without_app}')

        if issues == 0 and completed_without_app == 0:
            self.stdout.write('No inconsistencies found')
        else:
            self.stdout.write(f'Found {issues} portfolio inconsistencies and {completed_without_app} unapplied completed transactions')
