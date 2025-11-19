from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse, HttpResponseRedirect
from django.contrib.auth.decorators import login_required
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import get_user_model
from .views_security import ip_blocks, add_ip_block, remove_ip_block, resolve_security_event
from django.db.models import (
    Count, Sum, Q, Avg, F, ExpressionWrapper, fields,
    Case, When, Value, CharField, Max, FloatField
)
from django.db.models.functions import (
    TruncMonth, TruncDay, ExtractMonth, Cast
)
from django.utils import timezone
from django.core.paginator import Paginator
from django.urls import reverse
from django.core.mail import send_mail
from django.conf import settings
from django.views.decorators.http import require_http_methods
from django.db import transaction as db_transaction

User = get_user_model()

import logging
import json
from datetime import datetime, timedelta
from decimal import Decimal
from collections import defaultdict
from .views_modal_pages import user_detail, user_credit, holdings_adjust, holdings_transfer, transaction_detail
from .views_modal_pages import vault_create, vault_manage, security_scan_results, security_event_detail, approval_detail
from .views_modal_pages import approvals_bulk_action

from investors.models import Investor
from portfolios.models import Portfolio, Vault, CreditFacility, PortfolioAllocation, VaultAudit
from investors.models import User
from transactions.models import Transaction
from .models import SecurityEvent, ApprovalRequest
from transactions.models import Transaction
from .models import (
    AdminUserProfile, SystemLog, SecurityEvent, ApprovalRequest,
    SystemMetric, BlockedIP, AdminNotification
)
from dashboard.models import InspectionRequest
from .transaction_views import api_transaction_details


@staff_member_required
def admin_dashboard(request):
    """Main admin dashboard view"""
    
    # Get statistics
    total_users = Investor.objects.count()
    total_holdings = Portfolio.objects.aggregate(
        total_oz=Sum('total_holdings'),
        total_value=Sum('total_value_usd')
    )
    
    # Recent transactions
    recent_transactions = Transaction.objects.order_by('-created_at')[:10]
    
    # Security events
    recent_security_events = SecurityEvent.objects.order_by('-created_at')[:5]
    
    # Pending approvals
    pending_approvals = ApprovalRequest.objects.filter(status='pending').count()
    # Pending inspection requests
    pending_requests = InspectionRequest.objects.filter(status=InspectionRequest.STATUS_PENDING).count()
    recent_inspection_requests = InspectionRequest.objects.order_by('-created_at')[:5]
    
    # System metrics
    today = timezone.now().date()
    week_ago = today - timedelta(days=7)
    
    context = {
        'total_users': total_users,
        'total_holdings_oz': total_holdings['total_oz'] or 0,
        'total_holdings_value': total_holdings['total_value'] or 0,
        'recent_transactions': recent_transactions,
        'recent_security_events': recent_security_events,
        'pending_approvals': pending_approvals,
        'vaults': Vault.objects.all(),
        'pending_requests': pending_requests,
        'recent_inspection_requests': recent_inspection_requests,
    }
    
    return render(request, 'admin_dashboard/dashboard.html', context)


@staff_member_required
def users_management(request):
    """User management view"""
    
    # Get filter parameters
    status_filter = request.GET.get('status', 'all')
    role_filter = request.GET.get('role', 'all')
    search_query = request.GET.get('search', '')
    
    # Base queryset
    users = Investor.objects.all()
    
    # Apply filters
    if status_filter != 'all':
        users = users.filter(status=status_filter)
    
    if search_query:
        users = users.filter(
            Q(name__icontains=search_query) | 
            Q(email__icontains=search_query)
        )
    
    users = users.order_by('-created_at')[:50]  # Limit for performance
    
    # Statistics
    total_users = Investor.objects.count()
    verified_users = Investor.objects.filter(kyc_verified=True).count()
    pending_users = Investor.objects.filter(status='pending').count()
    suspended_users = Investor.objects.filter(status='suspended').count()
    
    context = {
        'users': users,
        'total_users': total_users,
        'verified_users': verified_users,
        'pending_users': pending_users,
        'suspended_users': suspended_users,
        'current_filters': {
            'status': status_filter,
            'role': role_filter,
            'search': search_query,
        }
    }
    
    return render(request, 'admin_dashboard/users.html', context)


@staff_member_required
def holdings_management(request):
    """Holdings management view"""
    
    # Get all portfolios with allocations
    portfolios = Portfolio.objects.prefetch_related('allocations__vault').all()
    
    # Vault statistics
    vault_stats = Vault.objects.annotate(
        total_holdings=Sum('allocations__amount'),
        total_value=Sum('allocations__current_value')
    ).all()
    
    # Total holdings
    total_holdings = Portfolio.objects.aggregate(
        total_oz=Sum('total_holdings'),
        total_value=Sum('total_value_usd')
    )
    
    context = {
        'portfolios': portfolios,
        'vault_stats': vault_stats,
        'total_holdings_oz': total_holdings['total_oz'] or 0,
        'total_holdings_value': total_holdings['total_value'] or 0,
        'all_vaults': Vault.objects.all(),
    }
    
    return render(request, 'admin_dashboard/holdings.html', context)


@staff_member_required
def transactions_monitoring(request):
    """Transaction monitoring view"""
    
    # Get filter parameters
    status_filter = request.GET.get('status', 'all')
    type_filter = request.GET.get('type', 'all')
    date_from = request.GET.get('date_from', '')
    date_to = request.GET.get('date_to', '')
    
    # Base queryset
    transactions = Transaction.objects.select_related('investor').all()
    
    # Apply filters
    if status_filter != 'all':
        transactions = transactions.filter(status=status_filter)
    
    if type_filter != 'all':
        transactions = transactions.filter(transaction_type=type_filter)
    
    if date_from:
        transactions = transactions.filter(created_at__date__gte=date_from)
    
    if date_to:
        transactions = transactions.filter(created_at__date__lte=date_to)
    
    transactions = transactions.order_by('-created_at')[:100]
    
    # Statistics
    today = timezone.now().date()
    week_ago = today - timedelta(days=7)
    
    total_transactions = Transaction.objects.count()
    pending_transactions = Transaction.objects.filter(status='pending').count()
    completed_transactions = Transaction.objects.filter(status='completed').count()
    volume_24h = Transaction.objects.filter(
        created_at__date=today,
        status='completed'
    ).aggregate(total=Sum('total_value'))['total'] or 0
    
    context = {
        'transactions': transactions,
        'total_transactions': total_transactions,
        'pending_transactions': pending_transactions,
        'completed_transactions': completed_transactions,
        'volume_24h': volume_24h,
        'current_filters': {
            'status': status_filter,
            'type': type_filter,
            'date_from': date_from,
            'date_to': date_to,
        }
    }
    
    return render(request, 'admin_dashboard/transactions.html', context)


@staff_member_required
def vaults_management(request):
    """Vault management view with enhanced statistics and filtering"""
    
    # Get filter parameters
    status_filter = request.GET.get('status', 'all')
    country_filter = request.GET.get('country', 'all')
    search_query = request.GET.get('search', '')
    
    # Base queryset with all related data. Wrap in try/except because local DB
    # may be missing recent migrations (causes OperationalError when annotating
    # on related tables that don't exist yet). If that happens, fall back to a
    # simpler queryset so the admin UI remains usable.
    logger = logging.getLogger(__name__)
    try:
        vaults = Vault.objects.prefetch_related(
            'allocations',
            'inspection_requests',
            'transaction_applications'
        ).annotate(
            total_allocated=Sum('allocations__amount'),
            allocation_value=Sum('allocations__current_value'),
            inspection_count=Count('inspection_requests'),
            transaction_count=Count('transaction_applications')
        )
        schema_ok = True
    except OperationalError as e:
        # Likely the transactions_transactionapplication table/column is missing
        logger.warning('Database schema incomplete for admin vaults view: %s', e)
        # Fall back to a simpler queryset without annotations that require joins
        vaults = Vault.objects.prefetch_related('allocations', 'inspection_requests').all()
        schema_ok = False
    
    # Apply filters
    if status_filter != 'all':
        vaults = vaults.filter(is_active=(status_filter == 'active'))
    
    if country_filter != 'all':
        vaults = vaults.filter(country=country_filter)
    
    if search_query:
        vaults = vaults.filter(
            Q(name__icontains=search_query) |
            Q(location__icontains=search_query) |
            Q(country__icontains=search_query)
        )
    
    # Calculate statistics
    total_vaults = Vault.objects.count()
    operational_vaults = Vault.objects.filter(is_active=True).count()
    maintenance_vaults = Vault.objects.filter(is_active=False).count()
    
    # Aggregate totals
    totals = Vault.objects.aggregate(
        total_capacity=Sum('total_capacity'),
        total_holdings=Sum('current_holdings'),
    )

    # Count vaults that have insurance enabled (boolean field)
    insured_vaults = Vault.objects.filter(insurance_covered=True).count()

    # Get unique countries for filter dropdown
    countries = Vault.objects.values_list('country', flat=True).distinct()

    # Calculate system-wide utilization
    total_capacity = totals['total_capacity'] or Decimal('0')
    total_holdings = totals['total_holdings'] or Decimal('0')
    system_utilization = (total_holdings / total_capacity * 100) if total_capacity else Decimal('0')
    
    context = {
        'vaults': vaults,
        'total_vaults': total_vaults,
        'operational_vaults': operational_vaults,
        'maintenance_vaults': maintenance_vaults,
        'system_utilization': system_utilization,
        'totals': totals,
        'insured_vaults': insured_vaults,
        'countries': countries,
        'current_filters': {
            'status': status_filter,
            'country': country_filter,
            'search': search_query,
        }
    }
    
    return render(request, 'admin_dashboard/vaults.html', context)


@staff_member_required
def security_center(request):
    """Enhanced security center view with comprehensive monitoring"""
    
    # Get filter parameters and pagination
    risk_level = request.GET.get('risk_level', 'all')
    event_type = request.GET.get('event_type', 'all')
    date_from = request.GET.get('date_from', '')
    date_to = request.GET.get('date_to', '')
    page = int(request.GET.get('page', 1))
    per_page = int(request.GET.get('per_page', 20))
    
    # Calculate time ranges
    now = timezone.now()
    today = now.date()
    hour_ago = now - timedelta(hours=1)
    day_ago = now - timedelta(days=1)
    week_ago = now - timedelta(days=7)
    
    # Base querysets with performance optimization
    security_events = SecurityEvent.objects.select_related(
        'user', 'resolved_by'
    ).order_by('-created_at')
    
    # Apply filters
    if risk_level != 'all':
        security_events = security_events.filter(risk_level=risk_level)
    if event_type != 'all':
        security_events = security_events.filter(event_type=event_type)
    if date_from:
        security_events = security_events.filter(created_at__date__gte=date_from)
    if date_to:
        security_events = security_events.filter(created_at__date__lte=date_to)
        
    # Calculate threat level
    high_risk_unresolved = security_events.filter(risk_level='high', resolved=False).count()
    medium_risk_unresolved = security_events.filter(risk_level='medium', resolved=False).count()
    failed_logins_hour = security_events.filter(
        event_type='failed_login',
        created_at__gte=hour_ago
    ).count()
    
    threat_level = 'low'
    if high_risk_unresolved > 5 or failed_logins_hour > 20:
        threat_level = 'critical'
    elif high_risk_unresolved > 2 or medium_risk_unresolved > 5:
        threat_level = 'high'
    elif high_risk_unresolved > 0 or medium_risk_unresolved > 2:
        threat_level = 'medium'
    
    # Last security scan info
    try:
        last_scan = SystemLog.objects.filter(
            log_type='security_scan'
        ).latest('timestamp')
        last_scan_time = last_scan.timestamp
        last_scan_findings = last_scan.details.get('findings', [])
    except SystemLog.DoesNotExist:
        last_scan_time = None
        last_scan_findings = []
    
    # Recent system logs and activity
    system_logs = SystemLog.objects.select_related('user').order_by('-timestamp')[:50]
    blocked_attempts = SystemLog.objects.filter(
        log_type='security_event',
        action='block_ip',
        timestamp__gte=day_ago
    ).count()
    
    # Access control statistics
    admin_users = User.objects.filter(is_staff=True).count()
    api_keys = getattr(settings, 'ACTIVE_API_KEYS', 0)
    two_factor_users = AdminUserProfile.objects.filter(two_factor_enabled=True).count()
    
    # Active sessions
    active_sessions = SystemLog.objects.filter(
        log_type='user_action',
        action='session_refresh',
        timestamp__gte=hour_ago
    ).values('user').distinct().count()

    # System monitoring metrics
    recent_metrics = (
        SystemMetric.objects.filter(
            metric_type__in=['security', 'access', 'audit'],
            timestamp__gte=week_ago
        )
        .order_by('metric_type', '-timestamp')
        .values('metric_type')
        .annotate(
            avg_value=Avg('metric_value'),
            max_value=Max('metric_value'),
            count=Count('id')
        )
    )
    
    # Today's statistics
    today = timezone.now().date()
    today_events = SecurityEvent.objects.filter(created_at__date=today)
    today_stats = {
        'total': today_events.count(),
        'high_risk': today_events.filter(risk_level='high').count(),
        'medium_risk': today_events.filter(risk_level='medium').count(),
        'low_risk': today_events.filter(risk_level='low').count(),
    }
    
    # Overall statistics
    total_events = SecurityEvent.objects.count()
    risk_distribution = SecurityEvent.objects.values('risk_level').annotate(
        count=Count('id')
    )
    event_types = SecurityEvent.objects.values('event_type').annotate(
        count=Count('id')
    )
    
    # Active security metrics
    active_metrics = (
        SystemMetric.objects.filter(
            metric_type__in=['security', 'access', 'audit'],
            is_active=True,
            timestamp__gte=week_ago  # Only show recent active metrics
        )
        .order_by('-updated_at')
        .values('metric_type')
        .annotate(
            avg_value=Avg('metric_value'),
            max_value=Max('metric_value'),
            count=Count('id')
        )
    )
    
    # Failed login attempts in last 24h
    yesterday = timezone.now() - timedelta(hours=24)
    failed_logins = SecurityEvent.objects.filter(
        event_type='failed_login',
        created_at__gte=yesterday
    ).count()
    
    context = {
        'security_events': security_events[:100],  # Limit for performance
        'system_logs': system_logs,
        'total_events': total_events,
        'today_stats': today_stats,
        'risk_distribution': risk_distribution,
        'event_types': event_types,
        'active_metrics': active_metrics,
        'failed_logins_24h': failed_logins,
        'unresolved_high_risk': SecurityEvent.objects.filter(
            risk_level='high', 
            resolved=False
        ).count(),
        'current_filters': {
            'risk_level': risk_level,
            'event_type': event_type,
            'date_from': date_from,
            'date_to': date_to,
        }
    }
    
    return render(request, 'admin_dashboard/security.html', context)


@staff_member_required
def approvals_queue(request):
    """Enhanced approvals queue view with comprehensive filtering and metrics"""
    
    # Get filter parameters from request
    status_filter = request.GET.get('status', 'pending')
    type_filter = request.GET.get('type', 'all')
    priority_filter = request.GET.get('priority', 'all')
    search_query = request.GET.get('search', '').strip()
    page = int(request.GET.get('page', 1))
    per_page = int(request.GET.get('per_page', 20))
    
    # Get pending withdrawals for quick actions
    pending_withdrawals = Transaction.objects.filter(
        transaction_type='withdrawal',
        status='pending'
    ).select_related('investor')[:10]
    
    # Base queryset with all related data
    approvals = ApprovalRequest.objects.select_related(
        'requester',
        'approver'
    )
    
    # Apply filters
    if status_filter != 'all':
        approvals = approvals.filter(status=status_filter)
    
    if type_filter != 'all':
        approvals = approvals.filter(approval_type=type_filter)
        
    if priority_filter != 'all':
        approvals = approvals.filter(priority=priority_filter)
    
    if search_query:
        approvals = approvals.filter(
            Q(subject__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(requester__username__icontains=search_query) |
            Q(requester__email__icontains=search_query)
        )
    
    # Default ordering
    approvals = approvals.order_by('-priority', '-created_at')
    
    # Get statistics
    total_count = approvals.count()
    stats = {
        'pending': ApprovalRequest.objects.filter(status='pending').count(),
        'approved': ApprovalRequest.objects.filter(status='approved').count(),
        'rejected': ApprovalRequest.objects.filter(status='rejected').count(),
    }
    
    # Calculate average response time for approved/rejected requests
    completed_requests = approvals.exclude(status='pending')\
                               .exclude(updated_at__isnull=True)\
                               .annotate(
                                   response_time=ExpressionWrapper(
                                       F('updated_at') - F('created_at'),
                                       output_field=fields.DurationField()
                                   )
                               )
    avg_response = completed_requests.aggregate(avg=Avg('response_time'))
    avg_hours = round(avg_response['avg'].total_seconds() / 3600, 1) if avg_response['avg'] else 0
    
    # Pagination
    start = (page - 1) * per_page
    end = start + per_page
    page_approvals = approvals[start:end]
    total_pages = (total_count + per_page - 1) // per_page
    
    # Get pending withdrawals for quick actions
    pending_withdrawals = Transaction.objects.filter(
        transaction_type='withdrawal',
        status='pending'
    ).select_related('investor')[:10]
    
    # Base queryset for approvals
    approvals = ApprovalRequest.objects.select_related('requester', 'approver')
    
    # Apply filters
    if status_filter != 'all':
        approvals = approvals.filter(status=status_filter)
    if type_filter != 'all':
        approvals = approvals.filter(approval_type=type_filter)
    if priority_filter != 'all':
        approvals = approvals.filter(priority=priority_filter)
    if search_query:
        approvals = approvals.filter(
            Q(subject__icontains=search_query) |
            Q(description__icontains=search_query)
        )
    
    # Order by priority and creation date
    approvals = approvals.order_by('-priority', '-created_at')
    
    # Pagination
    paginator = Paginator(approvals, per_page)
    page_approvals = paginator.get_page(page)
    
    # Calculate statistics
    total_pending = ApprovalRequest.objects.filter(status='pending').count()
    high_priority_pending = ApprovalRequest.objects.filter(
        status='pending',
        priority='high'
    ).count()
    
    # Group requests by type
    requests_by_type = ApprovalRequest.objects.values('approval_type').annotate(
        total=Count('id'),
        pending=Count('id', filter=Q(status='pending')),
        approved=Count('id', filter=Q(status='approved')),
        rejected=Count('id', filter=Q(status='rejected'))
    )
    
    # Average resolution time (in hours) for completed requests
    avg_resolution_time = ApprovalRequest.objects.filter(
        status__in=['approved', 'rejected'],
        resolved_at__isnull=False
    ).annotate(
        resolution_time=ExpressionWrapper(
            F('resolved_at') - F('created_at'),
            output_field=fields.DurationField()
        )
    ).aggregate(
        avg_time=Avg('resolution_time')
    )['avg_time']
    
    avg_hours = avg_resolution_time.total_seconds() / 3600 if avg_resolution_time else 0
    
    # Context data
    context = {
        'approvals': page_approvals,
        'total_count': total_count,
        'stats': stats,
        'withdrawal_options': [
            {'id': w.id, 'label': f'#{w.id} - {w.investor.name} - ${w.amount:,.2f}'} 
            for w in pending_withdrawals
        ],
        'investors': Investor.objects.all().order_by('name'),
        'vaults': Vault.objects.filter(is_active=True).order_by('name'),
        'approval_types': ApprovalRequest.APPROVAL_TYPES,
        'current_filters': {
            'status': status_filter,
            'type': type_filter,
            'priority': priority_filter,
            'search': search_query,
            'page': page
        },
        'pagination': {
            'current_page': page,
            'total_pages': paginator.num_pages,
            'has_next': page < paginator.num_pages,
            'has_previous': page > 1,
            'per_page': paginator.per_page,
            'total_count': paginator.count,
            'start_index': (page - 1) * paginator.per_page + 1,
            'end_index': min(page * paginator.per_page, paginator.count)
        },
        'stats': {
            'total_pending': total_pending,
            'high_priority_pending': high_priority_pending,
            'requests_by_type': requests_by_type,
            'avg_resolution_hours': round(avg_hours, 1)
        }
    }
    
    return render(request, 'admin_dashboard/approvals.html', context)
    
    # Prepare approvals JSON for frontend
    approvals_json = []
    for approval in page_approvals:
        approvals_json.append({
            'id': approval.id,
            'approval_type': approval.approval_type,
            'get_approval_type_display': dict(ApprovalRequest.APPROVAL_TYPES)[approval.approval_type],
            'subject': approval.subject,
            'description': approval.description,
            'amount': float(approval.amount) if approval.amount else None,
            'status': approval.status,
            'priority': approval.priority,
            'created_at': approval.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            'requester': {
                'username': approval.requester.username,
                'email': approval.requester.email
            } if approval.requester else None,
            'approver': {
                'username': approval.approver.username,
                'email': approval.approver.email
            } if approval.approver else None
        })
    
    context = {
        'approvals': page_approvals,
        'approvals_json': json.dumps(approvals_json, cls=DjangoJSONEncoder),
        'stats': {
            'total_pending': total_pending,
            'high_priority_pending': high_priority_pending,
            'requests_by_type': requests_by_type,
            'avg_response_hours': round(avg_hours, 1)
        },
        'filters': {
            'status': status_filter,
            'type': type_filter,
            'priority': priority_filter,
            'search': search_query
        },
        'pagination': {
            'current_page': page,
            'total_pages': paginator.num_pages,
            'total_count': paginator.count,
            'per_page': per_page,
            'has_previous': page > 1,
            'has_next': page < paginator.num_pages
        },
        'withdrawal_options': [
            {'id': w.id, 'label': f'#{w.id} - {w.investor.name} - ${w.amount:,.2f}'} 
            for w in pending_withdrawals
        ],
        'investors': Investor.objects.all().order_by('name'),
        'vaults': Vault.objects.filter(is_active=True).order_by('name'),
        'approval_types': ApprovalRequest.APPROVAL_TYPES
    }
    
    return render(request, 'admin_dashboard/approvals.html', context)


@staff_member_required
def inspection_requests_management(request):
    """Inspection requests management view"""
    status_filter = request.GET.get('status', 'all')
    search_query = request.GET.get('search', '')

    qs = InspectionRequest.objects.select_related('investor', 'vault').all()
    if status_filter != 'all':
        qs = qs.filter(status=status_filter)

    if search_query:
        qs = qs.filter(
            Q(contact_email__icontains=search_query) |
            Q(notes__icontains=search_query) |
            Q(investor__name__icontains=search_query)
        )

    qs = qs.order_by('-created_at')[:200]

    context = {
        'requests': qs,
        'current_filters': {
            'status': status_filter,
            'search': search_query
        }
    }

    return render(request, 'admin_dashboard/inspection_requests.html', context)


@staff_member_required
def inspection_request_action(request):
    """Handle quick actions from the inspection requests list (ack/complete/cancel)."""
    if request.method != 'POST':
        return redirect('admin_dashboard:inspection_requests')

    req_id = request.POST.get('id')
    action = request.POST.get('action')

    try:
        ir = InspectionRequest.objects.get(id=req_id)
    except InspectionRequest.DoesNotExist:
        messages.error(request, 'Inspection request not found.')
        return redirect('admin_dashboard:inspection_requests')

    old_status = ir.status
    if action == 'ack':
        ir.status = ir.STATUS_ACK
    elif action == 'complete':
        ir.status = ir.STATUS_COMPLETED
    elif action == 'cancel':
        ir.status = ir.STATUS_CANCELLED
    else:
        messages.error(request, 'Unknown action.')
        return redirect('admin_dashboard:inspection_requests')

    # Save change and record audit log
    ir.save()
    try:
        from dashboard.models import InspectionRequestAudit
        InspectionRequestAudit.objects.create(
            inspection_request=ir,
            changed_by=request.user,
            old_status=old_status,
            new_status=ir.status,
            note=f'Action performed via admin dashboard: {action}'
        )
    except Exception:
        # don't break on audit save failure
        pass

    messages.success(request, f'Inspection request {action} performed.')
    return redirect('admin_dashboard:inspection_requests')


@staff_member_required
def inspection_request_detail(request, request_id):
    """Show detail page for a single inspection request; allow adding internal comments/attachments."""
    try:
        ir = InspectionRequest.objects.select_related('investor', 'vault').get(id=request_id)
    except InspectionRequest.DoesNotExist:
        messages.error(request, 'Inspection request not found.')
        return redirect('admin_dashboard:inspection_requests')

    if request.method == 'POST':
        # Adding a comment or uploading an attachment
        comment_text = request.POST.get('comment')
        attachment = request.FILES.get('attachment')
        try:
            if comment_text:
                from dashboard.models import InspectionRequestComment
                InspectionRequestComment.objects.create(
                    inspection_request=ir,
                    author=request.user,
                    comment=comment_text
                )
            if attachment:
                from dashboard.models import InspectionRequestAttachment
                InspectionRequestAttachment.objects.create(
                    inspection_request=ir,
                    uploaded_by=request.user,
                    file=attachment
                )
            messages.success(request, 'Saved internal note/attachment.')
            return HttpResponseRedirect(reverse('admin_dashboard:inspection_request_detail', args=[ir.id]))
        except Exception as e:
            messages.error(request, f'Failed to save: {e}')

    comments = ir.comments.select_related('author').all()
    audits = ir.audit_logs.select_related('changed_by').all()
    attachments = ir.attachments.all()

    context = {
        'request_obj': ir,
        'comments': comments,
        'audits': audits,
        'attachments': attachments,
    }

    return render(request, 'admin_dashboard/inspection_request_detail.html', context)


@staff_member_required
def analytics_reports(request):
    """Enhanced analytics and reports view with comprehensive metrics"""
    
    # Time periods for comparison
    now = timezone.now()
    today = now.date()
    yesterday = today - timedelta(days=1)
    thirty_days_ago = now - timedelta(days=30)
    ninety_days_ago = now - timedelta(days=90)
    year_start = today.replace(month=1, day=1)
    
    # Business metrics - Revenue and Growth
    revenue_data = Transaction.objects.filter(
        status='completed'
    ).aggregate(
        total_revenue=Sum('total_value'),
        total_fees=Sum('transaction_fee') + Sum('storage_fee') + Sum('other_fees'),
        last_month_revenue=Sum('total_value', filter=Q(
            created_at__gte=now - timedelta(days=60),
            created_at__lt=now - timedelta(days=30)
        )),
        this_month_revenue=Sum('total_value', filter=Q(
            created_at__gte=now - timedelta(days=30)
        ))
    )
    
    # Calculate revenue growth
    if revenue_data['last_month_revenue'] and revenue_data['last_month_revenue'] > 0:
        revenue_growth = ((revenue_data['this_month_revenue'] or 0) - revenue_data['last_month_revenue']) / revenue_data['last_month_revenue'] * 100
    else:
        revenue_growth = 0
    
    # Monthly revenue trend with growth
    monthly_revenue = Transaction.objects.filter(
        status='completed',
        created_at__gte=ninety_days_ago
    ).annotate(
        month=TruncMonth('created_at')
    ).values('month').annotate(
        revenue=Sum('total_value'),
        fees=Sum('transaction_fee') + Sum('storage_fee') + Sum('other_fees'),
        transaction_count=Count('id')
    ).order_by('month')
    
    # User metrics with growth calculations
    user_metrics = Investor.objects.aggregate(
        total_users=Count('id'),
        active_users=Count('id', filter=Q(status='active')),
        new_users_30d=Count('id', filter=Q(created_at__gte=thirty_days_ago)),
        verified_users=Count('id', filter=Q(kyc_verified=True)),
        last_month_users=Count('id', filter=Q(
            created_at__lt=thirty_days_ago,
            created_at__gte=now - timedelta(days=60)
        ))
    )
    
    # Calculate user growth rate
    if user_metrics['last_month_users'] and user_metrics['last_month_users'] > 0:
        user_growth = (user_metrics['new_users_30d'] - user_metrics['last_month_users']) / user_metrics['last_month_users'] * 100
    else:
        user_growth = 0
    
    # Transaction metrics with growth and success rate
    tx_metrics = Transaction.objects.filter(
        created_at__gte=thirty_days_ago
    ).aggregate(
        total_volume=Sum('amount'),
        avg_transaction_size=Avg('amount'),
        total_transactions=Count('id'),
        successful_transactions=Count('id', filter=Q(status='completed')),
        buy_count=Count('id', filter=Q(transaction_type='buy')),
        sell_count=Count('id', filter=Q(transaction_type='sell')),
        last_month_volume=Sum('amount', filter=Q(
            created_at__lt=thirty_days_ago,
            created_at__gte=now - timedelta(days=60)
        ))
    )
    
    # Calculate success rate and volume growth
    if tx_metrics['total_transactions']:
        tx_metrics['success_rate'] = (tx_metrics['successful_transactions'] / tx_metrics['total_transactions']) * 100
    else:
        tx_metrics['success_rate'] = 0
        
    if tx_metrics['last_month_volume'] and tx_metrics['last_month_volume'] > 0:
        tx_metrics['volume_growth'] = ((tx_metrics['total_volume'] or 0) - tx_metrics['last_month_volume']) / tx_metrics['last_month_volume'] * 100
    else:
        tx_metrics['volume_growth'] = 0
    
    # Portfolio metrics
    portfolio_metrics = Portfolio.objects.aggregate(
        total_holdings=Sum('total_holdings'),
        total_value=Sum('total_value_usd'),
        avg_portfolio_value=Avg('total_value_usd'),
        total_unrealized_gain=Sum('unrealized_gain_loss')
    )
    
    # Vault utilization and metrics
    vault_metrics = Vault.objects.aggregate(
        total_capacity=Sum('total_capacity'),
        current_holdings=Sum('current_holdings'),
        total_vaults=Count('id'),
        insured_vaults=Count('id', filter=Q(insurance_covered=True))
    )
    
    # Customer segmentation by portfolio size
    portfolio_segments = Portfolio.objects.annotate(
        segment=Case(
            When(total_value_usd__gte=1000000, then=Value('Premium')),
            When(total_value_usd__gte=100000, then=Value('Gold')),
            When(total_value_usd__gte=10000, then=Value('Silver')),
            default=Value('Bronze'),
            output_field=CharField(),
        )
    ).values('segment').annotate(
        count=Count('id'),
        total_value=Sum('total_value_usd')
    )
    
    # Geographic distribution with more regions
    total_investors = Investor.objects.count()
    geographic_distribution = Investor.objects.values('country').annotate(
        count=Count('id'),
        total_value=Sum('portfolio__total_value_usd'),
        percentage=ExpressionWrapper(
            Cast(F('count') * 100.0 / total_investors, output_field=FloatField()),
            output_field=FloatField()
        )
    ).order_by('-count')
    
    # System health metrics
    health_metrics = {
        'avg_tx_processing_time': Transaction.objects.filter(
            status='completed',
            created_at__gte=thirty_days_ago
        ).aggregate(
            avg_time=Avg(F('completed_at') - F('created_at'))
        )['avg_time'],
        'pending_approvals': ApprovalRequest.objects.filter(status='pending').count(),
        'system_incidents': SecurityEvent.objects.filter(
            created_at__gte=thirty_days_ago,
            risk_level='high'
        ).count(),
    }
    
    context = {
        'revenue_data': revenue_data,
        'revenue_growth': revenue_growth,
        'monthly_revenue': monthly_revenue,
        'user_metrics': user_metrics,
        'user_growth': user_growth,
        'tx_metrics': tx_metrics,
        'portfolio_metrics': portfolio_metrics,
        'vault_metrics': vault_metrics,
        'portfolio_segments': portfolio_segments,
        'geographic_distribution': geographic_distribution,
        'health_metrics': health_metrics,
        'time_periods': {
            'today': today,
            'thirty_days_ago': thirty_days_ago,
            'year_start': year_start,
        }
    }
    
    return render(request, 'admin_dashboard/analytics.html', context)


@staff_member_required
def system_settings(request):
    """System settings view"""
    
    if request.method == 'POST':
        # Handle settings update
        # This would typically update system configuration
        pass
    
    context = {
        'settings': {
            'company_name': 'AurumX',
            'support_email': 'support@aurumx.com',
            'default_language': 'en',
            'session_timeout': 30,
            'require_2fa': True,
        }
    }
    
    return render(request, 'admin_dashboard/settings.html', context)


# API endpoints for AJAX requests
@staff_member_required
def api_dashboard_stats(request):
    """API endpoint for dashboard statistics"""
    
    today = timezone.now().date()
    week_ago = today - timedelta(days=7)
    
    stats = {
        'total_users': Investor.objects.count(),
        'new_users_week': Investor.objects.filter(created_at__date__gte=week_ago).count(),
        'total_holdings': Portfolio.objects.aggregate(total=Sum('total_holdings'))['total'] or 0,
        'total_value': Portfolio.objects.aggregate(total=Sum('total_value_usd'))['total'] or 0,
        'pending_transactions': Transaction.objects.filter(status='pending').count(),
        'completed_transactions': Transaction.objects.filter(status='completed').count(),
        'security_events': SecurityEvent.objects.filter(risk_level='high').count(),
        'pending_approvals': ApprovalRequest.objects.filter(status='pending').count(),
    }
    
    return JsonResponse(stats)


@staff_member_required
def api_user_action(request):
    """API endpoint for user actions"""
    
    if request.method == 'POST':
        data = json.loads(request.body)
        action = data.get('action')
        user_id = data.get('user_id')
        
        try:
            user = Investor.objects.get(id=user_id)
            
            if action == 'verify':
                user.kyc_verified = True
                user.status = 'active'
                user.save()
                
            elif action == 'suspend':
                user.status = 'suspended'
                user.save()
                
            elif action == 'activate':
                user.status = 'active'
                user.save()
            
            # Log the action
            SystemLog.objects.create(
                log_type='user_action',
                user=request.user,
                action=f'{action} user {user.email}',
                ip_address=request.META.get('REMOTE_ADDR'),
            )
            
            return JsonResponse({'success': True})
            
        except Investor.DoesNotExist:
            return JsonResponse({'error': 'User not found'}, status=404)
    
    return JsonResponse({'error': 'Invalid request'}, status=400)


@staff_member_required
@require_http_methods(["POST"])
def api_transaction_action(request):
    """Approve or reject transactions and update portfolio/vaults accordingly."""
    try:
        data = json.loads(request.body or '{}')
    except Exception:
        data = {}

    action = data.get('action')
    tx_id = data.get('transaction_id')

    if not action or not tx_id:
        return JsonResponse({'error': 'Missing action or transaction_id'}, status=400)

    try:
        tx = Transaction.objects.select_related('investor').get(id=tx_id)
    except Transaction.DoesNotExist:
        return JsonResponse({'error': 'Transaction not found'}, status=404)

    if action == 'approve':
        if tx.status in ['completed', 'cancelled', 'failed']:
            return JsonResponse({'error': f'Transaction already {tx.status}'}, status=400)

        with db_transaction.atomic():
            # Apply to portfolio (creates/updates allocations, marks completed)
            tx.apply_to_portfolio(processed_by=request.user)

            # Recompute vault current_holdings by summing allocations
            try:
                if tx.destination_vault:
                    vault = Vault.objects.get(name=tx.destination_vault)
                    total_alloc = PortfolioAllocation.objects.filter(vault=vault).aggregate(total=Sum('amount'))['total'] or 0
                    vault.current_holdings = total_alloc
                    vault.save(update_fields=['current_holdings', 'updated_at'])
            except Vault.DoesNotExist:
                pass

            # Log action
            SystemLog.objects.create(
                log_type='transaction',
                user=request.user,
                action='approve_transaction',
                details={'transaction_id': tx.id, 'investor_id': tx.investor_id}
            )

        return JsonResponse({'success': True, 'status': tx.status})

    if action == 'reject':
        if tx.status in ['completed', 'cancelled', 'failed']:
            return JsonResponse({'error': f'Transaction already {tx.status}'}, status=400)

        tx.status = 'cancelled'
        tx.save(update_fields=['status', 'updated_at'])

        SystemLog.objects.create(
            log_type='transaction',
            user=request.user,
            action='reject_transaction',
            details={'transaction_id': tx.id, 'investor_id': tx.investor_id}
        )
        return JsonResponse({'success': True, 'status': tx.status})

    return JsonResponse({'error': 'Unsupported action'}, status=400)


@staff_member_required
@require_http_methods(["POST"])
def api_refresh_gold_price(request):
    """Trigger a price refresh and portfolio valuation update."""
    from transactions.services import get_price_with_metadata
    from portfolios.services import update_portfolio_valuations
    price, meta = get_price_with_metadata()
    updated = update_portfolio_valuations()
    SystemLog.objects.create(log_type='system_event', user=request.user, action='refresh_gold_price', details={'price': str(price), 'updated': updated})
    return JsonResponse({'success': True, 'gold_price': float(price), 'portfolios_updated': updated, 'metadata': meta})


@staff_member_required
@require_http_methods(["POST"])
def api_vault_update(request):
    """Update vault properties: capacity, active state, storage fee, holdings override."""
    data = json.loads(request.body or '{}')
    vault_id = data.get('vault_id')
    if not vault_id:
        return JsonResponse({'error': 'vault_id required'}, status=400)
    try:
        vault = Vault.objects.get(id=vault_id)
    except Vault.DoesNotExist:
        return JsonResponse({'error': 'Vault not found'}, status=404)

    # Apply updates if present
    for field in ['is_active']:
        if field in data:
            setattr(vault, field, bool(data[field]))
    if 'total_capacity' in data:
        vault.total_capacity = Decimal(str(data['total_capacity']))
    if 'monthly_storage_fee_per_ounce' in data:
        vault.monthly_storage_fee_per_ounce = Decimal(str(data['monthly_storage_fee_per_ounce']))
    if 'current_holdings' in data:
        vault.current_holdings = Decimal(str(data['current_holdings']))
    vault.save()
    SystemLog.objects.create(log_type='system_event', user=request.user, action='vault_update', details={'vault_id': vault.id})
    return JsonResponse({'success': True})


@staff_member_required
@require_http_methods(["POST"])
def api_portfolio_adjust(request):
    """Manually adjust an investor's allocation and portfolio totals."""
    data = json.loads(request.body or '{}')
    investor_id = data.get('investor_id')
    vault_id = data.get('vault_id')
    delta_amount = Decimal(str(data.get('delta_amount', '0')))
    if not investor_id or not vault_id or delta_amount == 0:
        return JsonResponse({'error': 'investor_id, vault_id, delta_amount required'}, status=400)
    try:
        investor = Investor.objects.get(id=investor_id)
        portfolio = getattr(investor, 'portfolio', None) or Portfolio.objects.create(investor=investor)
        vault = Vault.objects.get(id=vault_id)
    except (Investor.DoesNotExist, Vault.DoesNotExist):
        return JsonResponse({'error': 'Investor or Vault not found'}, status=404)

    with db_transaction.atomic():
        allocation, _ = PortfolioAllocation.objects.get_or_create(portfolio=portfolio, vault=vault, defaults={'amount': Decimal('0'), 'percentage': Decimal('0.00')})
        new_amount = allocation.amount + delta_amount
        if new_amount < 0:
            return JsonResponse({'error': 'Resulting allocation cannot be negative'}, status=400)
        allocation.amount = new_amount
        allocation.save()

        # Recompute portfolio totals
        total_amount = sum(a.amount for a in portfolio.allocations.all())
        portfolio.total_holdings = total_amount
        # Keep average_cost unchanged here; valuation update will recompute current values
        portfolio.save()

        # Recompute allocation percentages
        for a in portfolio.allocations.all():
            a.percentage = (a.amount / total_amount * 100) if total_amount > 0 else Decimal('0.00')
            a.save()

        # Sync vault holdings
        vault.current_holdings = PortfolioAllocation.objects.filter(vault=vault).aggregate(total=Sum('amount'))['total'] or Decimal('0')
        vault.save(update_fields=['current_holdings'])

    SystemLog.objects.create(log_type='transaction', user=request.user, action='portfolio_adjust', details={'investor_id': investor_id, 'vault_id': vault_id, 'delta_amount': str(delta_amount)})
    return JsonResponse({'success': True})


@staff_member_required
@require_http_methods(["POST"])
def api_transfer_between_vaults(request):
    """Transfer holdings between two vaults for an investor."""
    data = json.loads(request.body or '{}')
    investor_id = data.get('investor_id')
    from_vault_id = data.get('from_vault_id')
    to_vault_id = data.get('to_vault_id')
    amount = Decimal(str(data.get('amount', '0')))
    if not investor_id or not from_vault_id or not to_vault_id or amount <= 0:
        return JsonResponse({'error': 'investor_id, from_vault_id, to_vault_id, amount required'}, status=400)

    try:
        investor = Investor.objects.get(id=investor_id)
        portfolio = getattr(investor, 'portfolio', None) or Portfolio.objects.create(investor=investor)
        from_vault = Vault.objects.get(id=from_vault_id)
        to_vault = Vault.objects.get(id=to_vault_id)
    except (Investor.DoesNotExist, Vault.DoesNotExist):
        return JsonResponse({'error': 'Investor or Vault not found'}, status=404)

    with db_transaction.atomic():
        try:
            from_alloc = PortfolioAllocation.objects.get(portfolio=portfolio, vault=from_vault)
        except PortfolioAllocation.DoesNotExist:
            return JsonResponse({'error': 'No holdings to transfer in source vault'}, status=400)
        if from_alloc.amount < amount:
            return JsonResponse({'error': 'Insufficient amount in source vault'}, status=400)
        from_alloc.amount -= amount
        from_alloc.save()

        to_alloc, _ = PortfolioAllocation.objects.get_or_create(portfolio=portfolio, vault=to_vault, defaults={'amount': Decimal('0'), 'percentage': Decimal('0.00')})
        to_alloc.amount += amount
        to_alloc.save()

        # Recompute percentages
        total_amount = sum(a.amount for a in portfolio.allocations.all())
        for a in portfolio.allocations.all():
            a.percentage = (a.amount / total_amount * 100) if total_amount > 0 else Decimal('0.00')
            a.save()

        # Sync vault totals
        for v in [from_vault, to_vault]:
            v.current_holdings = PortfolioAllocation.objects.filter(vault=v).aggregate(total=Sum('amount'))['total'] or Decimal('0')
            v.save(update_fields=['current_holdings'])

    SystemLog.objects.create(log_type='transaction', user=request.user, action='transfer_between_vaults', details={'investor_id': investor_id, 'from': from_vault_id, 'to': to_vault_id, 'amount': str(amount)})
    return JsonResponse({'success': True})


@staff_member_required
@require_http_methods(["POST"])
def api_credit_update(request):
    """Create or update an investor credit facility."""
    data = json.loads(request.body or '{}')
    investor_id = data.get('investor_id')
    if not investor_id:
        return JsonResponse({'error': 'investor_id required'}, status=400)
    try:
        investor = Investor.objects.get(id=investor_id)
    except Investor.DoesNotExist:
        return JsonResponse({'error': 'Investor not found'}, status=404)

    credit, _ = CreditFacility.objects.get_or_create(investor=investor)
    for field in ['total_limit_usd', 'used_amount_usd', 'interest_rate_apr', 'ltv_ratio']:
        if field in data:
            setattr(credit, field, Decimal(str(data[field])))
    if 'status' in data:
        credit.status = data['status']
    credit.save()
    SystemLog.objects.create(log_type='system_event', user=request.user, action='credit_update', details={'investor_id': investor_id})
    return JsonResponse({'success': True})


@staff_member_required
@require_http_methods(["POST"])
def api_approval_action(request):
    """Approve or reject an ApprovalRequest."""
    data = json.loads(request.body or '{}')
    approval_id = data.get('approval_id')
    action = data.get('action')
    if not approval_id or action not in ['approve', 'reject']:
        return JsonResponse({'error': 'approval_id and valid action required'}, status=400)
    try:
        approval = ApprovalRequest.objects.get(id=approval_id)
    except ApprovalRequest.DoesNotExist:
        return JsonResponse({'error': 'Approval not found'}, status=404)
    approval.status = 'approved' if action == 'approve' else 'rejected'
    approval.approver = request.user
    approval.save()
    SystemLog.objects.create(log_type='user_action', user=request.user, action='approval_action', details={'approval_id': approval_id, 'action': action})
    return JsonResponse({'success': True})


@staff_member_required
@require_http_methods(["POST"])
def api_email_test(request):
    """Send a test email using current EMAIL_* settings."""
    data = json.loads(request.body or '{}')
    to_email = data.get('to') or getattr(settings, 'SERVER_EMAIL', None)
    if not to_email:
        return JsonResponse({'error': 'Recipient email required'}, status=400)
    try:
        send_mail('AurumX Test Email', 'This is a test from AurumX admin.', settings.DEFAULT_FROM_EMAIL, [to_email], fail_silently=False)
        SystemLog.objects.create(log_type='system_event', user=request.user, action='email_test', details={'to': to_email})
        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)