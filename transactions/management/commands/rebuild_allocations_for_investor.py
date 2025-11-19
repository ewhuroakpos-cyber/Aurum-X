from django.core.management.base import BaseCommand
from investors.models import Investor
from transactions.models import Transaction
from portfolios.models import PortfolioAllocation, Portfolio, Vault
from decimal import Decimal
from django.db import transaction
from transactions.services import get_current_price


def _ensure_vault(name):
    if not name:
        name = 'Unallocated'
    v, _ = Vault.objects.get_or_create(
        name=name,
        defaults={
            'vault_type': 'custody',
            'location': name,
            'country': '',
            'total_capacity': Decimal('999999999.00000000'),
            'current_holdings': Decimal('0.00000000'),
            'monthly_storage_fee_per_ounce': Decimal('0.0000'),
            'insurance_covered': False,
            'is_active': False,
        }
    )
    return v


class Command(BaseCommand):
    help = 'Rebuild portfolio allocations for an investor from their completed transactions (dry-run by default).'

    def add_arguments(self, parser):
        parser.add_argument('--email', required=True, help='Investor email')
        parser.add_argument('--apply', action='store_true', help='Apply changes to DB (not dry-run)')

    def handle(self, *args, **options):
        email = options['email']
        do_apply = options['apply']
        try:
            inv = Investor.objects.get(email__iexact=email)
        except Investor.DoesNotExist:
            self.stdout.write(self.style.ERROR(f'Investor not found: {email}'))
            return

        self.stdout.write(f'Rebuilding allocations for investor {inv.id} - {inv.email} (apply={do_apply})')

        # Load completed transactions ordered chronologically
        txs = Transaction.objects.filter(investor=inv, status='completed').order_by('created_at')
        if not txs.exists():
            self.stdout.write('No completed transactions found')
            return

        # Simulate vault ledger: name -> {'qty': Decimal, 'cost': Decimal}
        ledger = {}

        def get_state(vname):
            if not vname:
                vname = 'Unallocated'
            return ledger.setdefault(vname, {'qty': Decimal('0'), 'cost': Decimal('0')})

        for tx in txs:
            ttype = tx.transaction_type
            amt = Decimal(tx.amount or 0)
            price = Decimal(tx.price_per_ounce or 0)

            if ttype == 'buy':
                dest = tx.destination_vault or 'Unallocated'
                state = get_state(dest)
                # add amount and cost
                state['qty'] += amt
                state['cost'] += amt * price

            elif ttype == 'sell':
                src = tx.source_vault or 'Unallocated'
                state = get_state(src)
                prev_qty = state['qty']
                prev_cost = state['cost']
                if prev_qty <= 0:
                    # nothing to reduce
                    state['qty'] = Decimal('0')
                    state['cost'] = Decimal('0')
                else:
                    remove = min(prev_qty, amt)
                    # proportionally reduce cost
                    cost_reduction = (remove / prev_qty) * prev_cost
                    state['qty'] = prev_qty - remove
                    state['cost'] = prev_cost - cost_reduction

            elif ttype == 'transfer':
                src = tx.source_vault or 'Unallocated'
                dest = tx.destination_vault or 'Unallocated'
                src_state = get_state(src)
                dest_state = get_state(dest)
                available = src_state['qty']
                move = min(available, amt)
                if move <= 0:
                    # nothing to move
                    continue
                # proportion of cost to move
                cost_to_move = (move / src_state['qty']) * src_state['cost'] if src_state['qty'] > 0 else Decimal('0')
                # update source
                src_state['qty'] = src_state['qty'] - move
                src_state['cost'] = src_state['cost'] - cost_to_move
                # update dest
                dest_state['qty'] = dest_state['qty'] + move
                dest_state['cost'] = dest_state['cost'] + cost_to_move

            else:
                # ignore other types (fees, interest, etc.) for allocation rebuild
                continue

        # Build a list of allocation candidates
        current_price = Decimal(str(get_current_price()))
        results = []
        total_qty = Decimal('0')
        total_market = Decimal('0')
        for vname, state in ledger.items():
            qty = state['qty']
            cost = state['cost']
            if qty <= 0:
                continue
            avg_cost = (cost / qty) if qty > 0 else Decimal('0')
            market = qty * current_price
            results.append({'vault_name': vname, 'qty': qty, 'cost': cost, 'avg_cost': avg_cost, 'market_value': market})
            total_qty += qty
            total_market += market

        if not results:
            self.stdout.write('No allocations computed (all zero after processing)')
            return

        # Show computed allocations
        self.stdout.write('Computed allocations:')
        for r in results:
            pct = (r['qty'] / total_qty * 100) if total_qty > 0 else Decimal('0')
            self.stdout.write(f"  {r['vault_name']}: qty={r['qty']} avg_cost={r['avg_cost']} market={r['market_value']} pct={pct}")

        # Apply to DB if requested
        if do_apply:
            with transaction.atomic():
                # Ensure portfolio exists
                try:
                    portfolio = inv.portfolio
                except Portfolio.DoesNotExist:
                    portfolio = Portfolio.objects.create(investor=inv)

                # Delete existing allocations
                PortfolioAllocation.objects.filter(portfolio=portfolio).delete()

                # Create/Update vaults and allocations
                for r in results:
                    v = _ensure_vault(r['vault_name'])
                    alloc = PortfolioAllocation.objects.create(
                        portfolio=portfolio,
                        vault=v,
                        amount=r['qty'],
                        percentage=(r['qty'] / total_qty * 100) if total_qty > 0 else Decimal('0'),
                        average_cost_per_ounce=r['avg_cost'],
                        current_value=r['market_value'],
                    )

                # Update portfolio totals
                portfolio.total_holdings = total_qty
                portfolio.total_value_usd = total_market
                portfolio.unrealized_gain_loss = total_market - sum(r['cost'] for r in results)
                portfolio.average_cost_per_ounce = (sum(r['cost'] for r in results) / total_qty) if total_qty > 0 else Decimal('0')
                portfolio.save()

            self.stdout.write(self.style.SUCCESS('Applied allocations to DB and updated portfolio'))
        else:
            self.stdout.write('Dry-run complete. Rerun with --apply to persist changes.')
