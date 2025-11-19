from django.db import models
from django.core.validators import MinValueValidator
from decimal import Decimal
from investors.models import Investor
from django.utils import timezone
from django.db import transaction as db_transaction
from decimal import Decimal
from portfolios.models import Portfolio, PortfolioAllocation, Vault
from django.conf import settings
from django.contrib.auth import get_user_model
import logging

logger = logging.getLogger(__name__)


class Transaction(models.Model):
    """Transaction model for gold purchases, sales, transfers, etc."""
    
    TRANSACTION_TYPES = [
        ('buy', 'Buy Gold'),
        ('sell', 'Sell Gold'),
        ('transfer', 'Transfer'),
        ('deposit', 'Deposit'),
        ('withdrawal', 'Withdrawal'),
        ('fee', 'Fee'),
        ('dividend', 'Dividend'),
        ('interest', 'Interest'),
    ]
    
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('cancelled', 'Cancelled'),
    ]
    
    # Basic Information
    investor = models.ForeignKey(Investor, on_delete=models.CASCADE, related_name='transactions')
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPES)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    
    # Transaction Details
    amount = models.DecimalField(
        max_digits=15, 
        decimal_places=8,
        validators=[MinValueValidator(Decimal('0.00000001'))],
        help_text="Amount in troy ounces"
    )
    price_per_ounce = models.DecimalField(
        max_digits=10, 
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
        help_text="Price per ounce in USD"
    )
    total_value = models.DecimalField(
        max_digits=15, 
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
        help_text="Total transaction value in USD"
    )
    
    # Fees and Costs
    transaction_fee = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        default=Decimal('0.00')
    )
    storage_fee = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        default=Decimal('0.00')
    )
    other_fees = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        default=Decimal('0.00')
    )
    
    # Vault Information
    source_vault = models.CharField(max_length=100, blank=True)
    destination_vault = models.CharField(max_length=100, blank=True)
    
    # Payment Information
    payment_method = models.CharField(
        max_length=20,
        choices=[
            ('wire_transfer', 'Wire Transfer'),
            ('ach', 'ACH Transfer'),
            ('credit_card', 'Credit Card'),
            ('crypto', 'Cryptocurrency'),
            ('check', 'Check'),
        ],
        blank=True
    )
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    # Additional Information
    reference_number = models.CharField(max_length=100, blank=True, unique=True)
    notes = models.TextField(blank=True)
    processed_by = models.ForeignKey(
        'auth.User', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='processed_transactions'
    )
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Transaction'
        verbose_name_plural = 'Transactions'
    
    def __str__(self):
        return f"{self.get_transaction_type_display()} - {self.investor.name} - {self.amount} oz"
    
    def save(self, *args, **kwargs):
        # Auto-calculate total value
        if not self.total_value and self.amount and self.price_per_ounce:
            self.total_value = self.amount * self.price_per_ounce
        super().save(*args, **kwargs)
    
    @property
    def net_amount(self):
        """Calculate net amount after fees."""
        return self.total_value - self.transaction_fee - self.storage_fee - self.other_fees

    def apply_to_portfolio(self, processed_by=None):
        """Apply a completed transaction to the investor's portfolio.

        This method is idempotent for transactions already marked completed.
        It will create a Portfolio if one doesn't exist, update totals and allocations,
        and mark this transaction as completed.
        """
        # If transaction already marked completed, ensure we have a TransactionApplication record
        # If application exists, nothing to do. If not, create the application and return.
        if self.status == 'completed':
            try:
                _ = self.application
                return
            except TransactionApplication.DoesNotExist:
                # Attempt to resolve a vault for existing completed txs, prefer destination then source
                try:
                    vault_obj = None
                    if self.destination_vault:
                        vault_obj = Vault.objects.filter(name=self.destination_vault).first()
                    if not vault_obj and self.source_vault:
                        vault_obj = Vault.objects.filter(name=self.source_vault).first()
                except Exception:
                    vault_obj = None
                # create the application record to mark as applied
                TransactionApplication.objects.create(transaction=self, processed_by=processed_by, vault=vault_obj)
                return

        applied_vault = None
        with db_transaction.atomic():
            investor = self.investor
            logger.debug('Applying transaction %s for investor %s', getattr(self, 'id', None), investor)
            # Debug prints for test tracing
            print(f"DEBUG: apply_to_portfolio start; tx_id={getattr(self,'id',None)} investor={investor.id}")
            # Ensure portfolio exists (use get_or_create to avoid RelatedObjectDoesNotExist)
            portfolio, _created = Portfolio.objects.get_or_create(investor=investor)
            # Cache reverse relation on investor instance so subsequent attribute access sees it
            try:
                setattr(investor, 'portfolio', portfolio)
            except Exception:
                pass
            logger.debug('Portfolio for investor %s: %s (created=%s)', investor, portfolio, _created)
            print(f"DEBUG: portfolio obtained id={getattr(portfolio,'id',None)} created={_created}")

            previous_total_holdings = portfolio.total_holdings or Decimal('0')
            previous_total_value = portfolio.total_value_usd or Decimal('0')

            # Handle different transaction types
            if self.transaction_type == 'buy':
                new_total_holdings = previous_total_holdings + self.amount
                new_total_value = previous_total_value + (self.amount * self.price_per_ounce)
                
                # Try to find the destination vault
                # If destination_vault is blank or doesn't exist, use an 'Unallocated' vault so holdings are tracked
                vault_obj = None
                if self.destination_vault:
                    try:
                        vault_obj = Vault.objects.get(name=self.destination_vault)
                    except Vault.DoesNotExist:
                        vault_obj = None

                if not vault_obj:
                    # Ensure there's an 'Unallocated' vault to capture holdings without a destination
                    vault_obj, _ = Vault.objects.get_or_create(
                        name='Unallocated',
                        defaults={
                            'vault_type': 'custody',
                            'location': 'Unallocated',
                            'country': '',
                            'total_capacity': Decimal('999999999.00000000'),
                            'current_holdings': Decimal('0.00000000'),
                            'monthly_storage_fee_per_ounce': Decimal('0.0000'),
                            'insurance_covered': False,
                            'is_active': False,
                        }
                    )

                # Update or create allocation in the resolved vault
                allocation, created = PortfolioAllocation.objects.get_or_create(
                    portfolio=portfolio,
                    vault=vault_obj,
                    defaults={
                        'amount': Decimal('0.0'),
                        'percentage': Decimal('0.00'),
                        'average_cost_per_ounce': self.price_per_ounce
                    }
                )
                # Compute new allocation amount and cost basis properly
                previous_alloc_amount = allocation.amount or Decimal('0')
                allocation.amount = previous_alloc_amount + self.amount
                # Update average cost per ounce as weighted average
                if previous_alloc_amount > 0:
                    total_cost = previous_alloc_amount * allocation.average_cost_per_ounce + self.amount * self.price_per_ounce
                    allocation.average_cost_per_ounce = total_cost / allocation.amount
                else:
                    allocation.average_cost_per_ounce = self.price_per_ounce

                allocation.current_value = allocation.amount * self.price_per_ounce
                allocation.save()
                # record applied vault for this transaction
                applied_vault = vault_obj
                
            elif self.transaction_type == 'sell':
                new_total_holdings = previous_total_holdings - self.amount
                new_total_value = previous_total_value - (self.amount * self.price_per_ounce)
                
                # Update source vault allocation
                try:
                    vault_obj = Vault.objects.get(name=self.source_vault)
                    allocation = PortfolioAllocation.objects.get(portfolio=portfolio, vault=vault_obj)
                    allocation.amount = allocation.amount - self.amount
                    allocation.current_value = allocation.amount * self.price_per_ounce
                    allocation.save()
                    applied_vault = vault_obj
                except (Vault.DoesNotExist, PortfolioAllocation.DoesNotExist):
                    pass
                
            elif self.transaction_type == 'transfer':
                # Transfers don't change total holdings/value, just move between vaults
                new_total_holdings = previous_total_holdings
                new_total_value = previous_total_value
                
                try:
                    # Deduct from source vault
                    source_vault = Vault.objects.get(name=self.source_vault)
                    source_alloc = PortfolioAllocation.objects.get(portfolio=portfolio, vault=source_vault)
                    source_alloc.amount = source_alloc.amount - self.amount
                    source_alloc.current_value = source_alloc.amount * self.price_per_ounce
                    source_alloc.save()
                    
                    # Add to destination vault
                    dest_vault = Vault.objects.get(name=self.destination_vault)
                    dest_alloc, created = PortfolioAllocation.objects.get_or_create(
                        portfolio=portfolio,
                        vault=dest_vault,
                        defaults={
                            'amount': self.amount,
                            'percentage': Decimal('0.00'),
                            'average_cost_per_ounce': source_alloc.average_cost_per_ounce
                        }
                    )
                    if not created:
                        dest_alloc.amount = dest_alloc.amount + self.amount
                        dest_alloc.current_value = dest_alloc.amount * self.price_per_ounce
                        dest_alloc.save()
                    applied_vault = dest_vault
                except (Vault.DoesNotExist, PortfolioAllocation.DoesNotExist):
                    pass
            else:
                # For other transaction types, just update status
                new_total_holdings = previous_total_holdings
                new_total_value = previous_total_value

            # Update portfolio totals
            if new_total_holdings > 0:
                portfolio.average_cost_per_ounce = new_total_value / new_total_holdings
            else:
                portfolio.average_cost_per_ounce = Decimal('0.00')
                
            portfolio.total_holdings = new_total_holdings
            portfolio.total_value_usd = new_total_value
            
            # Calculate unrealized gain/loss
            current_market_value = new_total_holdings * self.price_per_ounce
            portfolio.unrealized_gain_loss = current_market_value - new_total_value
            
            portfolio.save()

            # Recompute allocation percentages across all allocations
            allocations = list(portfolio.allocations.select_related('vault').all())
            total_amount = sum(a.amount for a in allocations) if allocations else Decimal('0')
            
            for a in allocations:
                a.percentage = (a.amount / total_amount * 100) if total_amount > 0 else Decimal('0.00')
                a.current_value = a.amount * self.price_per_ounce  # Update current value with latest price
                a.save()

            # Mark transaction completed
            self.status = 'completed'
            self.processed_by = processed_by
            self.completed_at = timezone.now()
            self.save()
            
            # Update all portfolio values
            update_portfolio_after_transaction(self)

            # Record that we've applied this transaction to avoid double-applying
            try:
                TransactionApplication.objects.create(transaction=self, processed_by=processed_by, vault=applied_vault)
            except Exception:
                # Ignore if the application already exists or on race conditions
                pass


class TransactionApplication(models.Model):
    """Record that a transaction has been applied to a portfolio to avoid double-applying.

    This is a separate model instead of a field on Transaction to keep migrations minimal and explicit.
    """
    transaction = models.OneToOneField('Transaction', on_delete=models.CASCADE, related_name='application')
    applied_at = models.DateTimeField(auto_now_add=True)
    processed_by = models.ForeignKey(get_user_model(), on_delete=models.SET_NULL, null=True, blank=True)
    vault = models.ForeignKey(Vault, on_delete=models.SET_NULL, null=True, blank=True, related_name='transaction_applications')

    class Meta:
        verbose_name = 'Transaction Application'
        verbose_name_plural = 'Transaction Applications'

    def __str__(self):
        # Use reference number when available for readability
        identifier = getattr(self.transaction, 'reference_number', None) or getattr(self.transaction, 'id', None)
        vault_name = getattr(self.vault, 'name', None) or 'Unknown'
        return f"Applied: {identifier} at {self.applied_at} (vault={vault_name})"


def update_portfolio_after_transaction(transaction):
    """
    Update portfolio values after a transaction is completed.
    This ensures all calculations are accurate and up-to-date.
    """
    from portfolios.services import update_portfolio_valuations
    update_portfolio_valuations()


class WithdrawalRequest(models.Model):
    """Withdrawal requests that require approval"""
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('cancelled', 'Cancelled'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed')
    ]

    WITHDRAWAL_TYPES = [
        ('bank_transfer', 'Bank Transfer'),
        ('wire', 'Wire Transfer'),
        ('crypto', 'Cryptocurrency'),
        ('check', 'Check'),
        ('other', 'Other')
    ]

    # Basic Information
    investor = models.ForeignKey(Investor, on_delete=models.CASCADE, related_name='withdrawal_requests')
    amount_oz = models.DecimalField(
        max_digits=15,
        decimal_places=8,
        validators=[MinValueValidator(Decimal('0.00000001'))],
        help_text="Amount in troy ounces"
    )
    withdrawal_type = models.CharField(max_length=20, choices=WITHDRAWAL_TYPES)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')

    # Withdrawal Details
    price_per_ounce = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
        help_text="Price per ounce in USD at time of request"
    )
    total_value_usd = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
        help_text="Total withdrawal value in USD"
    )

    # Source Information
    source_vault = models.ForeignKey(
        Vault,
        on_delete=models.PROTECT,
        related_name='withdrawal_requests',
        help_text="Vault from which to withdraw"
    )

    # Payment Details
    bank_name = models.CharField(max_length=200, blank=True)
    account_number = models.CharField(max_length=50, blank=True)
    routing_number = models.CharField(max_length=50, blank=True)
    swift_code = models.CharField(max_length=50, blank=True)
    crypto_address = models.CharField(max_length=200, blank=True)
    beneficiary_name = models.CharField(max_length=200, blank=True)
    beneficiary_address = models.TextField(blank=True)

    # Processing Information
    processing_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    withdrawal_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    net_amount_usd = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
        help_text="Net amount after fees in USD"
    )

    # Admin Fields
    approved_by = models.ForeignKey(
        'auth.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='approved_withdrawals'
    )
    processed_by = models.ForeignKey(
        'auth.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='processed_withdrawals'
    )
    approval_notes = models.TextField(blank=True)
    admin_notes = models.TextField(blank=True)

    # Compliance Fields
    kyc_verified = models.BooleanField(default=False)
    aml_check_passed = models.BooleanField(default=False)
    compliance_notes = models.TextField(blank=True)

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    reference_number = models.CharField(max_length=100, unique=True, blank=True)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Withdrawal Request'
        verbose_name_plural = 'Withdrawal Requests'

    def __str__(self):
        return f"Withdrawal - {self.investor.name} - {self.amount_oz} oz (${self.total_value_usd})"

    def save(self, *args, **kwargs):
        # Calculate total value if not set
        if not self.total_value_usd and self.amount_oz and self.price_per_ounce:
            self.total_value_usd = self.amount_oz * self.price_per_ounce
        
        # Calculate net amount
        self.net_amount_usd = self.total_value_usd - self.processing_fee - self.withdrawal_fee
        
        super().save(*args, **kwargs)

    def approve(self, approved_by, notes=''):
        """Approve the withdrawal request"""
        if self.status != 'pending':
            raise ValueError("Can only approve pending requests")
        
        self.status = 'approved'
        self.approved_by = approved_by
        self.approved_at = timezone.now()
        if notes:
            self.approval_notes = notes
        self.save()

    def reject(self, rejected_by, notes):
        """Reject the withdrawal request"""
        if self.status != 'pending':
            raise ValueError("Can only reject pending requests")
        
        self.status = 'rejected'
        self.approved_by = rejected_by  # Store who rejected it
        self.approval_notes = notes
        self.save()

    def process(self):
        """Process an approved withdrawal by creating a transaction"""
        if self.status != 'approved':
            raise ValueError("Can only process approved requests")
        
        # Create the actual withdrawal transaction
        with db_transaction.atomic():
            transaction = Transaction.objects.create(
                investor=self.investor,
                transaction_type='withdrawal',
                status='processing',
                amount=self.amount_oz,
                price_per_ounce=self.price_per_ounce,
                total_value=self.total_value_usd,
                transaction_fee=self.processing_fee,
                other_fees=self.withdrawal_fee,
                source_vault=self.source_vault.name,
                payment_method=self.withdrawal_type,
                notes=f"Withdrawal Request #{self.id}"
            )
            
            self.status = 'processing'
            self.save()
            
            return transaction


class TransactionDocument(models.Model):
    """Documents related to transactions (receipts, confirmations, etc.)."""

    DOCUMENT_TYPES = [
        ('receipt', 'Receipt'),
        ('confirmation', 'Confirmation'),
        ('invoice', 'Invoice'),
        ('contract', 'Contract'),
        ('transfer_proof', 'Transfer Proof'),
        ('other', 'Other'),
    ]

    transaction = models.ForeignKey(Transaction, on_delete=models.CASCADE, related_name='documents')
    document_type = models.CharField(max_length=20, choices=DOCUMENT_TYPES)
    title = models.CharField(max_length=255)
    file = models.FileField(upload_to='transaction_documents/%Y/%m/%d/')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        ref = getattr(self.transaction, 'reference_number', None) or getattr(self.transaction, 'id', None)
        return f"{ref} - {self.title}"

    class Meta:
        ordering = ['-uploaded_at']


