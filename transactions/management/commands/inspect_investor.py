from django.core.management.base import BaseCommand
from django.core.management import call_command
from investors.models import Investor
from portfolios.models import PortfolioAllocation, Portfolio
from transactions.models import Transaction, TransactionApplication
from decimal import Decimal

class Command(BaseCommand):
    help = 'Inspect a single investor by email (allocations, transactions). Optionally reapply completed transactions and recalc.'

    def add_arguments(self, parser):
        parser.add_argument('--email', required=True, help='Investor email to inspect')
        parser.add_argument('--reapply', action='store_true', help='Reapply completed transactions without application for this investor')

    def _print_snapshot(self, inv):
        self.stdout.write(f'Investor: {inv.id} - {inv.name} <{inv.email}>')
        portfolio = getattr(inv, 'portfolio', None)
        if not portfolio:
            self.stdout.write('  No portfolio found')
            return
        self.stdout.write(f'  Portfolio id={portfolio.id} holdings={portfolio.total_holdings} value={portfolio.total_value_usd} avg_cost={portfolio.average_cost_per_ounce} unrealized={portfolio.unrealized_gain_loss}')
        allocs = list(PortfolioAllocation.objects.filter(portfolio=portfolio).select_related('vault').all())
        if not allocs:
            self.stdout.write('  No allocations found')
        else:
            self.stdout.write('  Allocations:')
            for a in allocs:
                self.stdout.write(f'    id={a.id} vault={a.vault.name} amount={a.amount} avg_cost={a.average_cost_per_ounce} current_value={a.current_value} percentage={a.percentage}')
        txs = list(Transaction.objects.filter(investor=inv).order_by('-created_at')[:50])
        if not txs:
            self.stdout.write('  No transactions')
        else:
            self.stdout.write('  Recent transactions:')
            for t in txs:
                app = TransactionApplication.objects.filter(transaction=t).first()
                has_app = bool(app)
                vault_name = app.vault.name if app and app.vault else ''
                self.stdout.write(f'    id={t.id} ref={t.reference_number or ""} type={t.transaction_type} amount={t.amount} price={t.price_per_ounce} total={t.total_value} status={t.status} applied={has_app} vault={vault_name}')

    def handle(self, *args, **options):
        email = options.get('email')
        do_reapply = options.get('reapply')
        try:
            inv = Investor.objects.get(email__iexact=email)
        except Investor.DoesNotExist:
            self.stdout.write(self.style.ERROR(f'No investor found for email: {email}'))
            return

        self.stdout.write(self.style.MIGRATE_HEADING('Snapshot before any actions:'))
        self._print_snapshot(inv)

        # Find completed but unapplied transactions for this investor
        unapplied = Transaction.objects.filter(investor=inv, status='completed', application__isnull=True)
        self.stdout.write(f'Found {unapplied.count()} completed transactions without application for this investor')

        if do_reapply and unapplied.exists():
            applied = 0
            for tx in unapplied.select_related('investor'):
                try:
                    tx.apply_to_portfolio(processed_by=tx.processed_by)
                    TransactionApplication.objects.get_or_create(transaction=tx, processed_by=tx.processed_by)
                    applied += 1
                except Exception as e:
                    self.stdout.write(self.style.ERROR(f'Failed to apply tx {tx.id}: {e}'))
            self.stdout.write(self.style.SUCCESS(f'Applied {applied} transactions'))

            # Recalculate all portfolios (or we could limit to this investor's portfolio)
            call_command('update_portfolios')

        self.stdout.write(self.style.MIGRATE_HEADING('Snapshot after actions:'))
        self._print_snapshot(inv)
