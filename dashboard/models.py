from django.db import models
from django.utils import timezone

from investors.models import Investor
from portfolios.models import Vault
from django.conf import settings
from django.contrib.auth import get_user_model

User = get_user_model()


class InspectionRequest(models.Model):
    STATUS_PENDING = 'pending'
    STATUS_ACK = 'acknowledged'
    STATUS_COMPLETED = 'completed'
    STATUS_CANCELLED = 'cancelled'

    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending'),
        (STATUS_ACK, 'Acknowledged'),
        (STATUS_COMPLETED, 'Completed'),
        (STATUS_CANCELLED, 'Cancelled'),
    ]

    vault = models.ForeignKey(Vault, on_delete=models.PROTECT, related_name='inspection_requests')
    investor = models.ForeignKey(Investor, on_delete=models.SET_NULL, null=True, blank=True, related_name='inspection_requests')
    contact_email = models.EmailField(blank=True)
    preferred_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Inspection Request'
        verbose_name_plural = 'Inspection Requests'

    def __str__(self):
        inv = self.investor.name if self.investor else self.contact_email or 'Anonymous'
        return f"InspectionRequest({self.vault.name} by {inv})"


class InspectionRequestComment(models.Model):
    """Internal admin comments / notes for an inspection request."""
    inspection_request = models.ForeignKey(InspectionRequest, on_delete=models.CASCADE, related_name='comments')
    author = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        who = self.author.get_full_name() if self.author else 'System'
        return f"Comment by {who} on {self.created_at:%Y-%m-%d %H:%M}"


class InspectionRequestAudit(models.Model):
    """Audit log for status changes and important actions on an inspection request."""
    inspection_request = models.ForeignKey(InspectionRequest, on_delete=models.CASCADE, related_name='audit_logs')
    changed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    old_status = models.CharField(max_length=20, blank=True)
    new_status = models.CharField(max_length=20, blank=True)
    note = models.TextField(blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp']

    def __str__(self):
        who = self.changed_by.get_full_name() if self.changed_by else 'System'
        return f"{self.inspection_request} {self.old_status}→{self.new_status} by {who} at {self.timestamp:%Y-%m-%d %H:%M}"


class InspectionRequestAttachment(models.Model):
    """Optional file attachments uploaded by admins for an inspection request."""
    inspection_request = models.ForeignKey(InspectionRequest, on_delete=models.CASCADE, related_name='attachments')
    uploaded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    file = models.FileField(upload_to='inspection_attachments/%Y/%m/%d/')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-uploaded_at']

    def __str__(self):
        return f"Attachment for {self.inspection_request} uploaded at {self.uploaded_at:%Y-%m-%d %H:%M}"
