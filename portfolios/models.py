from django.db import models
from django.core.validators import MinValueValidator
from decimal import Decimal
from investors.models import Investor


class Vault(models.Model):
    """Physical vault locations for gold storage."""
    
    VAULT_TYPES = [
        ('switzerland', 'Switzerland'),
        ('singapore', 'Singapore'),
        ('dubai', 'Dubai'),
        ('new_york', 'New York'),
        ('london', 'London'),
        ('custody', 'Allocated Custody'),
    ]
    
    name = models.CharField(max_length=100, unique=True)
    vault_type = models.CharField(max_length=20, choices=VAULT_TYPES)
    location = models.CharField(max_length=255)
    country = models.CharField(max_length=100)
    
    # Capacity and Storage
    total_capacity = models.DecimalField(
        max_digits=15, 
        decimal_places=8,
        validators=[MinValueValidator(Decimal('0.00000001'))],
        help_text="Total capacity in troy ounces"
    )
    current_holdings = models.DecimalField(
        max_digits=15, 
        decimal_places=8,
        default=Decimal('0.00000000'),
        validators=[MinValueValidator(Decimal('0.00000000'))]
    )
    
    # Storage Fees
    monthly_storage_fee_per_ounce = models.DecimalField(
        max_digits=10, 
        decimal_places=4,
        default=Decimal('0.0000'),
        help_text="Monthly storage fee per ounce in USD"
    )
    
    # Security and Compliance
    insurance_covered = models.BooleanField(default=True)
    audit_frequency = models.CharField(
        max_length=20,
        choices=[
            ('daily', 'Daily'),
            ('weekly', 'Weekly'),
            ('monthly', 'Monthly'),
            ('quarterly', 'Quarterly'),
        ],
        default='monthly'
    )
    last_audit = models.DateTimeField(null=True, blank=True)
    
    # Metadata
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['name']
        verbose_name = 'Vault'
        verbose_name_plural = 'Vaults'
    
    def __str__(self):
        return f"{self.name} ({self.location})"
    
    @property
    def available_capacity(self):
        return self.total_capacity - self.current_holdings
    
    @property
    def utilization_percentage(self):
        if self.total_capacity > 0:
            return (self.current_holdings / self.total_capacity) * 100
        return 0


class Portfolio(models.Model):
    """Investor portfolio containing gold holdings across vaults."""
    
    investor = models.OneToOneField(Investor, on_delete=models.CASCADE, related_name='portfolio')
    
    # Portfolio Summary
    total_holdings = models.DecimalField(
        max_digits=15, 
        decimal_places=8,
        default=Decimal('0.00000000'),
        validators=[MinValueValidator(Decimal('0.00000000'))],
        help_text="Total gold holdings in troy ounces"
    )
    total_value_usd = models.DecimalField(
        max_digits=15, 
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
        help_text="Total portfolio value in USD"
    )
    average_cost_per_ounce = models.DecimalField(
        max_digits=10, 
        decimal_places=2,
        default=Decimal('0.00'),
        help_text="Average cost basis per ounce in USD"
    )
    
    # Performance Metrics
    unrealized_gain_loss = models.DecimalField(
        max_digits=15, 
        decimal_places=2,
        default=Decimal('0.00'),
        help_text="Unrealized gain/loss in USD"
    )
    realized_gain_loss = models.DecimalField(
        max_digits=15, 
        decimal_places=2,
        default=Decimal('0.00'),
        help_text="Realized gain/loss in USD"
    )
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_valuation = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        ordering = ['-updated_at']
        verbose_name = 'Portfolio'
        verbose_name_plural = 'Portfolios'
    
    def __str__(self):
        return f"Portfolio - {self.investor.name}"
    
    @property
    def total_return_percentage(self):
        if self.average_cost_per_ounce > 0 and self.total_holdings > 0:
            total_cost = self.total_holdings * self.average_cost_per_ounce
            if total_cost > 0:
                return ((self.unrealized_gain_loss + self.realized_gain_loss) / total_cost) * 100
        return 0


class PortfolioAllocation(models.Model):
    """Individual vault allocations within a portfolio."""
    
    portfolio = models.ForeignKey(Portfolio, on_delete=models.CASCADE, related_name='allocations')
    vault = models.ForeignKey(Vault, on_delete=models.CASCADE, related_name='allocations')
    
    # Allocation Details
    amount = models.DecimalField(
        max_digits=15, 
        decimal_places=8,
        validators=[MinValueValidator(Decimal('0.00000001'))],
        help_text="Amount allocated in troy ounces"
    )
    percentage = models.DecimalField(
        max_digits=5, 
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
        help_text="Percentage of total portfolio"
    )
    
    # Cost Information
    average_cost_per_ounce = models.DecimalField(
        max_digits=10, 
        decimal_places=2,
        default=Decimal('0.00')
    )
    current_value = models.DecimalField(
        max_digits=15, 
        decimal_places=2,
        default=Decimal('0.00')
    )
    
    # Allocation Status
    is_active = models.BooleanField(default=True)
    allocated_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ['portfolio', 'vault']
        ordering = ['-amount']
        verbose_name = 'Portfolio Allocation'
        verbose_name_plural = 'Portfolio Allocations'
    
    def __str__(self):
        return f"{self.portfolio.investor.name} - {self.vault.name} ({self.amount} oz)"
    
    def save(self, *args, **kwargs):
        # Auto-calculate current value
        if self.amount and self.average_cost_per_ounce:
            self.current_value = self.amount * self.average_cost_per_ounce
        super().save(*args, **kwargs)

    @property
    def market_value(self):
        """Current market value based on current gold price."""
        from transactions.services import get_current_price
        try:
            current_price = Decimal(str(get_current_price()))
            return self.amount * current_price
        except:
            return self.current_value

    @property
    def cost_basis(self):
        """Total cost basis for this allocation."""
        return self.amount * self.average_cost_per_ounce

    @property
    def gain_loss(self):
        """Unrealized gain/loss for this allocation."""
        return self.market_value - self.cost_basis

    @property
    def gain_loss_percentage(self):
        """Percentage gain/loss for this allocation."""
        if self.cost_basis > 0:
            return (self.gain_loss / self.cost_basis) * 100
        return Decimal('0.00')


class PortfolioPerformance(models.Model):
    """Historical performance tracking for portfolios."""
    
    portfolio = models.ForeignKey(Portfolio, on_delete=models.CASCADE, related_name='performance_history')
    
    # Performance Metrics
    date = models.DateField()
    total_value = models.DecimalField(max_digits=15, decimal_places=2)
    total_holdings = models.DecimalField(max_digits=15, decimal_places=8)
    gold_price = models.DecimalField(max_digits=10, decimal_places=2)
    
    # Calculated Fields
    daily_return = models.DecimalField(max_digits=10, decimal_places=4, default=Decimal('0.0000'))
    cumulative_return = models.DecimalField(max_digits=10, decimal_places=4, default=Decimal('0.0000'))
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['portfolio', 'date']
        ordering = ['-date']
        verbose_name = 'Portfolio Performance'
        verbose_name_plural = 'Portfolio Performance History'
    
    def __str__(self):
        return f"{self.portfolio.investor.name} - {self.date} - ${self.total_value}"


# Credit facility backed by investor's portfolio
class CreditFacility(models.Model):
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('inactive', 'Inactive'),
        ('closed', 'Closed'),
        ('pending', 'Pending'),
    ]

    investor = models.OneToOneField(Investor, on_delete=models.CASCADE, related_name='credit_facility')
    total_limit_usd = models.DecimalField(max_digits=15, decimal_places=2, default=Decimal('0.00'))
    used_amount_usd = models.DecimalField(max_digits=15, decimal_places=2, default=Decimal('0.00'))
    interest_rate_apr = models.DecimalField(max_digits=6, decimal_places=3, default=Decimal('0.000'))
    ltv_ratio = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'), help_text='Loan-to-Value %')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='inactive')
    next_payment_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Credit Facility'
        verbose_name_plural = 'Credit Facilities'

    def __str__(self):
        return f"Credit Facility - {self.investor.name}"

    @property
    def available_credit_usd(self):
        return self.total_limit_usd - self.used_amount_usd


# Vault audits (third-party or internal)
class VaultAudit(models.Model):
    STATUS_CHOICES = [
        ('passed', 'Passed'),
        ('failed', 'Failed'),
        ('in_progress', 'In Progress'),
        ('scheduled', 'Scheduled'),
    ]

    vault = models.ForeignKey(Vault, on_delete=models.CASCADE, related_name='audits')
    performed_at = models.DateTimeField()
    auditor = models.CharField(max_length=255)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='passed')
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-performed_at']
        verbose_name = 'Vault Audit'
        verbose_name_plural = 'Vault Audits'

    def __str__(self):
        return f"{self.vault.name} - {self.performed_at.date()} - {self.status}"

