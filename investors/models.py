from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from decimal import Decimal


class Investor(models.Model):
    """Investor model representing individual and institutional investors."""
    
    INVESTOR_TYPES = [
        ('individual', 'Individual'),
        ('institutional', 'Institutional'),
        ('family_office', 'Family Office'),
        ('sovereign', 'Sovereign'),
    ]
    
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('inactive', 'Inactive'),
        ('pending', 'Pending Approval'),
        ('suspended', 'Suspended'),
    ]
    
    # Basic Information
    user = models.OneToOneField(User, on_delete=models.CASCADE, null=True, blank=True)
    name = models.CharField(max_length=255, help_text="Full name or company name")
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=20, blank=True)
    
    # Investor Details
    investor_type = models.CharField(max_length=20, choices=INVESTOR_TYPES, default='individual')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    
    # Financial Information
    total_portfolio_value = models.DecimalField(
        max_digits=15, 
        decimal_places=2, 
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
        help_text="Total portfolio value in USD"
    )
    
    # Compliance & Verification
    kyc_verified = models.BooleanField(default=False)
    aml_verified = models.BooleanField(default=False)
    accreditation_verified = models.BooleanField(default=False)
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_login = models.DateTimeField(null=True, blank=True)
    
    # Additional Information
    country = models.CharField(max_length=100, blank=True)
    risk_tolerance = models.CharField(
        max_length=20,
        choices=[
            ('conservative', 'Conservative'),
            ('moderate', 'Moderate'),
            ('aggressive', 'Aggressive'),
        ],
        default='moderate'
    )
    # Per-user language preference (ISO code, e.g. 'en', 'fr')
    preferred_language = models.CharField(max_length=10, blank=True, null=True,
                                          help_text='Optional preferred interface language (ISO code)')
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Investor'
        verbose_name_plural = 'Investors'
    
    def __str__(self):
        return f"{self.name} ({self.investor_type})"
    
    @property
    def is_active(self):
        return self.status == 'active'
    
    @property
    def is_verified(self):
        return self.kyc_verified and self.aml_verified


class InvestorProfile(models.Model):
    """Extended profile information for investors."""
    
    investor = models.OneToOneField(Investor, on_delete=models.CASCADE, related_name='profile')
    
    # Professional Information
    company = models.CharField(max_length=255, blank=True)
    job_title = models.CharField(max_length=100, blank=True)
    industry = models.CharField(max_length=100, blank=True)
    
    # Investment Preferences
    investment_goals = models.TextField(blank=True)
    preferred_vault_locations = models.JSONField(default=list, blank=True)
    minimum_investment = models.DecimalField(max_digits=15, decimal_places=2, default=Decimal('0.00'))
    maximum_investment = models.DecimalField(max_digits=15, decimal_places=2, null=True, blank=True)
    
    # Contact Preferences
    preferred_contact_method = models.CharField(
        max_length=20,
        choices=[
            ('email', 'Email'),
            ('phone', 'Phone'),
            ('sms', 'SMS'),
        ],
        default='email'
    )
    newsletter_subscription = models.BooleanField(default=True)
    
    # Additional Data
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"Profile for {self.investor.name}"


class InvestorDocument(models.Model):
    """Documents associated with investors (KYC, contracts, etc.)."""
    
    DOCUMENT_TYPES = [
        ('kyc_id', 'KYC - Identity Document'),
        ('kyc_address', 'KYC - Address Proof'),
        ('kyc_income', 'KYC - Income Proof'),
        ('accreditation', 'Accreditation Letter'),
        ('contract', 'Investment Contract'),
        ('other', 'Other'),
    ]
    
    investor = models.ForeignKey(Investor, on_delete=models.CASCADE, related_name='documents')
    document_type = models.CharField(max_length=20, choices=DOCUMENT_TYPES)
    title = models.CharField(max_length=255)
    file = models.FileField(upload_to='investor_documents/%Y/%m/%d/')
    uploaded_at = models.DateTimeField(auto_now_add=True)
    is_verified = models.BooleanField(default=False)
    verified_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        ordering = ['-uploaded_at']
    
    def __str__(self):
        return f"{self.investor.name} - {self.title}"


