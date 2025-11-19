from django.test import TestCase
from django.contrib.auth.models import User
from decimal import Decimal
from investors.models import Investor
from portfolios.models import Vault
from transactions.models import Transaction, TransactionDocument


class TransactionApplyTests(TestCase):
    def setUp(self):
        # Create a user and investor
        self.user = User.objects.create_user(username='tester', password='pass')
        self.investor = Investor.objects.create(user=self.user, name='Tester', email='tester@example.com')
        # Create a vault
        self.vault = Vault.objects.create(
            name='Test Vault',
            vault_type='custody',
            location='Test Location',
            country='Testland',
            total_capacity=Decimal('1000'),
            current_holdings=Decimal('0'),
        )

    def test_pending_transaction_applies_to_portfolio(self):
        # Create a pending buy transaction
        tx = Transaction.objects.create(
            investor=self.investor,
            transaction_type='buy',
            status='pending',
            amount=Decimal('1.5'),
            price_per_ounce=Decimal('1755.20'),
            total_value=Decimal('1.5') * Decimal('1755.20'),
            destination_vault=self.vault.name,
            payment_method='wire_transfer',
        )

        # Initially no portfolio
        self.assertFalse(hasattr(self.investor, 'portfolio'))

        # Apply transaction
        tx.apply_to_portfolio(processed_by=None)

        # Reload investor and portfolio
        investor = Investor.objects.get(pk=self.investor.pk)
        self.assertTrue(hasattr(investor, 'portfolio'))
        portfolio = investor.portfolio

        # Check portfolio totals
        self.assertEqual(portfolio.total_holdings, Decimal('1.5'))
        expected_value = Decimal('1.5') * Decimal('1755.20')
        self.assertEqual(portfolio.total_value_usd, expected_value)

        # Check allocation exists
        allocations = portfolio.allocations.filter(vault__name=self.vault.name)
        self.assertTrue(allocations.exists())
        alloc = allocations.first()
        self.assertEqual(alloc.amount, Decimal('1.5'))

    def test_apply_idempotent_when_already_completed(self):
        tx = Transaction.objects.create(
            investor=self.investor,
            transaction_type='buy',
            status='pending',
            amount=Decimal('0.5'),
            price_per_ounce=Decimal('1755.20'),
            total_value=Decimal('0.5') * Decimal('1755.20'),
            destination_vault=self.vault.name,
            payment_method='wire_transfer',
        )

        tx.apply_to_portfolio(processed_by=None)
        # run again should not duplicate
        tx.apply_to_portfolio(processed_by=None)

        portfolio = Investor.objects.get(pk=self.investor.pk).portfolio
        self.assertEqual(portfolio.total_holdings, Decimal('0.5'))