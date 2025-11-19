from django.contrib import admin
from .models import AdminUserProfile, SystemLog, SecurityEvent, ApprovalRequest, SystemMetric, EmailConfig


@admin.register(AdminUserProfile)
class AdminUserProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'role', 'two_factor_enabled', 'last_login_ip', 'created_at']
    list_filter = ['role', 'two_factor_enabled', 'created_at']
    search_fields = ['user__username', 'user__email', 'last_login_ip']
    readonly_fields = ['created_at', 'updated_at']
    
    fieldsets = (
        ('User Information', {
            'fields': ('user', 'role')
        }),
        ('Security Settings', {
            'fields': ('permissions', 'two_factor_enabled', 'last_login_ip')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(SystemLog)
class SystemLogAdmin(admin.ModelAdmin):
    list_display = ['timestamp', 'log_type', 'action', 'user', 'ip_address']
    list_filter = ['log_type', 'timestamp', 'user']
    search_fields = ['action', 'user__username', 'ip_address']
    readonly_fields = ['timestamp']
    date_hierarchy = 'timestamp'
    
    fieldsets = (
        ('Log Information', {
            'fields': ('log_type', 'action', 'details')
        }),
        ('User Information', {
            'fields': ('user', 'ip_address', 'user_agent')
        }),
        ('Timestamp', {
            'fields': ('timestamp',)
        }),
    )


@admin.register(SecurityEvent)
class SecurityEventAdmin(admin.ModelAdmin):
    list_display = ['created_at', 'event_type', 'risk_level', 'user', 'resolved', 'ip_address']
    list_filter = ['event_type', 'risk_level', 'resolved', 'created_at']
    search_fields = ['description', 'user__username', 'ip_address']
    readonly_fields = ['created_at']
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('Event Information', {
            'fields': ('event_type', 'risk_level', 'description')
        }),
        ('User Information', {
            'fields': ('user', 'ip_address', 'user_agent')
        }),
        ('Resolution', {
            'fields': ('resolved', 'resolved_by', 'resolved_at')
        }),
        ('Timestamp', {
            'fields': ('created_at',)
        }),
    )
    
    actions = ['mark_as_resolved', 'mark_as_unresolved']
    
    def mark_as_resolved(self, request, queryset):
        queryset.update(resolved=True, resolved_by=request.user, resolved_at=timezone.now())
        self.message_user(request, f'{queryset.count()} security events marked as resolved.')
    mark_as_resolved.short_description = "Mark selected events as resolved"
    
    def mark_as_unresolved(self, request, queryset):
        queryset.update(resolved=False, resolved_by=None, resolved_at=None)
        self.message_user(request, f'{queryset.count()} security events marked as unresolved.')
    mark_as_unresolved.short_description = "Mark selected events as unresolved"


@admin.register(ApprovalRequest)
class ApprovalRequestAdmin(admin.ModelAdmin):
    list_display = ['id', 'approval_type', 'subject', 'requester', 'priority', 'status', 'created_at', 'resolved_at', 'approver']
    list_filter = ['approval_type', 'priority', 'status', ('resolved_at', admin.EmptyFieldListFilter), 'created_at']
    search_fields = ['subject', 'description', 'requester__username', 'approver__username']
    readonly_fields = ['created_at', 'updated_at', 'resolved_at']
    date_hierarchy = 'created_at'
    ordering = ['-priority', '-created_at']
    
    fieldsets = (
        ('Request Information', {
            'fields': ('approval_type', 'subject', 'description', 'amount', 'priority')
        }),
        ('Users', {
            'fields': ('requester', 'approver')
        }),
        ('Status', {
            'fields': ('status', 'notes')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at', 'resolved_at'),
            'classes': ('collapse',)
        }),
    )
    
    actions = ['approve_requests', 'reject_requests']
    
    def approve_requests(self, request, queryset):
        now = timezone.now()
        queryset.filter(status='pending').update(
            status='approved', 
            approver=request.user, 
            updated_at=now,
            resolved_at=now
        )
        self.message_user(request, f'{queryset.count()} requests approved.')
    approve_requests.short_description = "Approve selected requests"
    
    def reject_requests(self, request, queryset):
        now = timezone.now()
        queryset.filter(status='pending').update(
            status='rejected', 
            approver=request.user, 
            updated_at=now,
            resolved_at=now
        )
        self.message_user(request, f'{queryset.count()} requests rejected.')
    reject_requests.short_description = "Reject selected requests"
    
    def has_add_permission(self, request):
        return True
    
    def has_change_permission(self, request, obj=None):
        # Only allow editing if the request is pending or if user is superuser
        if not obj or request.user.is_superuser:
            return True
        return obj.status == 'pending'


@admin.register(SystemMetric)
class SystemMetricAdmin(admin.ModelAdmin):
    list_display = ['metric_name', 'metric_value', 'timestamp']
    list_filter = ['timestamp']
    search_fields = ['metric_name']
    readonly_fields = ['timestamp']
    date_hierarchy = 'timestamp'


@admin.register(EmailConfig)
class EmailConfigAdmin(admin.ModelAdmin):
    list_display = ('name', 'enabled', 'host', 'port', 'use_tls', 'use_ssl', 'username', 'updated_at')
    list_editable = ('enabled',)
    search_fields = ('name', 'host', 'username')