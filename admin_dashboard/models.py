from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


class AdminUserProfile(models.Model):
    """Extended profile for admin users"""
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    role = models.CharField(max_length=50, choices=[
        ('super_admin', 'Super Admin'),
        ('admin', 'Admin'),
        ('moderator', 'Moderator'),
        ('analyst', 'Analyst'),
    ], default='admin')
    permissions = models.JSONField(default=dict, blank=True)
    last_login_ip = models.GenericIPAddressField(null=True, blank=True)
    two_factor_enabled = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username} - {self.role}"


class SystemLog(models.Model):
    """System activity logs"""
    LOG_TYPES = [
        ('user_action', 'User Action'),
        ('system_event', 'System Event'),
        ('security_event', 'Security Event'),
        ('error', 'Error'),
        ('transaction', 'Transaction'),
    ]
    
    log_type = models.CharField(max_length=20, choices=LOG_TYPES)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    action = models.CharField(max_length=200)
    details = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-timestamp']
    
    def __str__(self):
        return f"{self.log_type}: {self.action}"


class SecurityEvent(models.Model):
    """Security-related events and alerts"""
    RISK_LEVELS = [
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('critical', 'Critical'),
    ]
    
    EVENT_TYPES = [
        ('login_attempt', 'Login Attempt'),
        ('failed_login', 'Failed Login'),
        ('suspicious_activity', 'Suspicious Activity'),
        ('account_lockout', 'Account Lockout'),
        ('permission_denied', 'Permission Denied'),
        ('data_access', 'Data Access'),
    ]
    
    event_type = models.CharField(max_length=30, choices=EVENT_TYPES)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    risk_level = models.CharField(max_length=10, choices=RISK_LEVELS, default='low')
    description = models.TextField()
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    resolved = models.BooleanField(default=False)
    resolved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='resolved_events')
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.event_type} - {self.risk_level}"


class ApprovalRequest(models.Model):
    """Approval requests for sensitive operations"""
    APPROVAL_TYPES = [
        ('balance_adjustment', 'Balance Adjustment'),
        ('user_verification', 'User Verification'),
        ('transaction_override', 'Transaction Override'),
        ('vault_access', 'Vault Access'),
        ('system_change', 'System Change'),
        ('withdrawal', 'Withdrawal Request'),
    ]
    
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('cancelled', 'Cancelled'),
    ]
    
    PRIORITY_CHOICES = [
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('critical', 'Critical'),
    ]
    
    approval_type = models.CharField(max_length=30, choices=APPROVAL_TYPES)
    requester = models.ForeignKey(User, on_delete=models.CASCADE, related_name='approval_requests')
    approver = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_requests')
    subject = models.CharField(max_length=200)
    description = models.TextField()
    amount = models.DecimalField(max_digits=15, decimal_places=2, null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='medium')
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.approval_type}: {self.subject}"


class SystemMetric(models.Model):
    """System performance metrics"""
    METRIC_TYPES = [
        ('security', 'Security'),
        ('access', 'Access Control'),
        ('audit', 'Audit'),
        ('performance', 'Performance'),
        ('storage', 'Storage'),
        ('transaction', 'Transaction'),
        ('system', 'System'),
    ]
    
    metric_name = models.CharField(max_length=100)
    metric_type = models.CharField(max_length=20, choices=METRIC_TYPES, default='system')
    metric_value = models.FloatField()
    metadata = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-updated_at']
        indexes = [
            models.Index(fields=['metric_name', '-timestamp']),
            models.Index(fields=['metric_type', '-timestamp']),
            models.Index(fields=['is_active', '-updated_at'])
        ]
    
    def __str__(self):
        return f"{self.get_metric_type_display()} - {self.metric_name}: {self.metric_value} ({self.timestamp})"


class BlockedIP(models.Model):
    """IP addresses blocked for suspicious activity"""
    ip_address = models.GenericIPAddressField(unique=True)
    reason = models.CharField(max_length=200)
    blocked_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    blocked_by = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True)
    notes = models.TextField(blank=True)
    is_permanent = models.BooleanField(default=False)

    class Meta:
        verbose_name = 'Blocked IP'
        verbose_name_plural = 'Blocked IPs'
        ordering = ['-blocked_at']

    def __str__(self):
        return f"{self.ip_address} (blocked: {self.blocked_at})"


class AdminNotification(models.Model):
    """System notifications for admin users"""
    PRIORITY_LEVELS = [
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('critical', 'Critical')
    ]

    title = models.CharField(max_length=200)
    message = models.TextField()
    priority = models.CharField(max_length=10, choices=PRIORITY_LEVELS, default='medium')
    recipient = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='admin_notifications')
    read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['recipient', '-created_at']),
            models.Index(fields=['priority', '-created_at'])
        ]

    def __str__(self):
        return f"{self.title} - {self.priority} ({self.created_at})"

    def mark_as_read(self):
        """Mark the notification as read"""
        if not self.read:
            self.read = True
            self.read_at = timezone.now()
            self.save()


class EmailConfig(models.Model):
    """SMTP configuration editable from the admin."""
    name = models.CharField(max_length=50, default='Default')
    enabled = models.BooleanField(default=True)
    host = models.CharField(max_length=255, default='smtp.gmail.com')
    port = models.IntegerField(default=587)
    use_tls = models.BooleanField(default=True)
    use_ssl = models.BooleanField(default=False)
    username = models.CharField(max_length=255, blank=True)
    password = models.CharField(max_length=255, blank=True)
    default_from_email = models.CharField(max_length=255, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Email Configuration'
        verbose_name_plural = 'Email Configuration'

    def __str__(self):
        return f"{self.name} ({'enabled' if self.enabled else 'disabled'})"