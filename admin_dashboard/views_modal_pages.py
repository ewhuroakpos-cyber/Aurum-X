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


from investors.models import Investor
from portfolios.models import Portfolio, Vault, CreditFacility, PortfolioAllocation, VaultAudit
from transactions.models import Transaction
from .models import SecurityEvent, ApprovalRequest

@staff_member_required
def user_detail(request, user_id):
    user = get_object_or_404(User, id=user_id)
    investor = get_object_or_404(Investor, user=user)
    portfolio = get_object_or_404(Portfolio, investor=investor)
    
    # Get user's activity and stats
    transactions = Transaction.objects.filter(investor=investor).order_by('-created_at')[:10]
    vaults = PortfolioAllocation.objects.filter(portfolio=portfolio).select_related('vault')
    credit_facility = CreditFacility.objects.filter(investor=investor).first()
    
    context = {
        'user': user,
        'investor': investor,
        'portfolio': portfolio,
        'recent_transactions': transactions,
        'vault_allocations': vaults,
        'credit_facility': credit_facility,
        'active_tab': 'users'
    }
    return render(request, 'admin_dashboard/users/detail.html', context)

@staff_member_required
def user_credit(request, user_id):
    user = get_object_or_404(User, id=user_id)
    investor = get_object_or_404(Investor, user=user)
    credit_facility = CreditFacility.objects.filter(investor=investor).first()
    
    if request.method == 'POST':
        credit_limit = Decimal(request.POST.get('credit_limit', 0))
        credit_used = Decimal(request.POST.get('credit_used', 0))
        interest_rate = Decimal(request.POST.get('interest_rate', 0))
        
        if not credit_facility:
            credit_facility = CreditFacility.objects.create(
                investor=investor,
                credit_limit=credit_limit,
                credit_used=credit_used,
                interest_rate=interest_rate
            )
        else:
            credit_facility.credit_limit = credit_limit
            credit_facility.credit_used = credit_used
            credit_facility.interest_rate = interest_rate
            credit_facility.save()
            
        return redirect('admin_dashboard:user_detail', user_id=user_id)
    
    context = {
        'user': user,
        'investor': investor,
        'credit_facility': credit_facility,
        'active_tab': 'users'
    }
    return render(request, 'admin_dashboard/users/credit.html', context)

@staff_member_required
def holdings_adjust(request, investor_id, vault_id):
    investor = get_object_or_404(Investor, id=investor_id)
    vault = get_object_or_404(Vault, id=vault_id)
    portfolio = get_object_or_404(Portfolio, investor=investor)
    allocation = get_object_or_404(PortfolioAllocation, portfolio=portfolio, vault=vault)
    
    if request.method == 'POST':
        delta_amount = Decimal(request.POST.get('delta_amount', 0))
        allocation.current_amount += delta_amount
        allocation.save()
        
        # Create audit record
        VaultAudit.objects.create(
            vault=vault,
            investor=investor,
            action_type='ADJUST',
            amount=delta_amount,
            final_amount=allocation.current_amount
        )
        
        return redirect('admin_dashboard:holdings')
    
    context = {
        'investor': investor,
        'vault': vault,
        'allocation': allocation,
        'active_tab': 'holdings'
    }
    return render(request, 'admin_dashboard/holdings/adjust.html', context)

@staff_member_required
def holdings_transfer(request, investor_id, vault_id):
    investor = get_object_or_404(Investor, id=investor_id)
    from_vault = get_object_or_404(Vault, id=vault_id)
    portfolio = get_object_or_404(Portfolio, investor=investor)
    from_allocation = get_object_or_404(PortfolioAllocation, portfolio=portfolio, vault=from_vault)
    available_vaults = Vault.objects.exclude(id=vault_id)
    
    if request.method == 'POST':
        amount = Decimal(request.POST.get('amount', 0))
        to_vault_id = request.POST.get('to_vault_id')
        to_vault = get_object_or_404(Vault, id=to_vault_id)
        
        with db_transaction.atomic():
            # Deduct from source
            from_allocation.current_amount -= amount
            from_allocation.save()
            
            # Add to destination
            to_allocation, created = PortfolioAllocation.objects.get_or_create(
                portfolio=portfolio,
                vault=to_vault,
                defaults={'current_amount': 0}
            )
            to_allocation.current_amount += amount
            to_allocation.save()
            
            # Create audit records
            VaultAudit.objects.create(
                vault=from_vault,
                investor=investor,
                action_type='TRANSFER_OUT',
                amount=-amount,
                final_amount=from_allocation.current_amount
            )
            VaultAudit.objects.create(
                vault=to_vault,
                investor=investor,
                action_type='TRANSFER_IN',
                amount=amount,
                final_amount=to_allocation.current_amount
            )
        
        return redirect('admin_dashboard:holdings')
    
    context = {
        'investor': investor,
        'from_vault': from_vault,
        'allocation': from_allocation,
        'available_vaults': available_vaults,
        'active_tab': 'holdings'
    }
    return render(request, 'admin_dashboard/holdings/transfer.html', context)

@staff_member_required
def transaction_detail(request, transaction_id):
    transaction = get_object_or_404(Transaction, id=transaction_id)
    context = {
        'transaction': transaction,
        'active_tab': 'transactions'
    }
    return render(request, 'admin_dashboard/transactions/detail.html', context)

@staff_member_required
def vault_create(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        vault_type = request.POST.get('type')
        description = request.POST.get('description', '')
        location = request.POST.get('location', '')
        capacity = Decimal(request.POST.get('capacity', 0))
        
        vault = Vault.objects.create(
            name=name,
            vault_type=vault_type,
            description=description,
            location=location,
            total_capacity=capacity,
            current_capacity=0,
            is_active=True
        )
        
        return redirect('admin_dashboard:vaults')
    
    context = {
        'vault_types': Vault.VAULT_TYPES,
        'active_tab': 'vaults'
    }
    return render(request, 'admin_dashboard/vaults/create.html', context)

@staff_member_required
def vault_manage(request, vault_id):
    vault = get_object_or_404(Vault, id=vault_id)
    allocations = PortfolioAllocation.objects.filter(vault=vault).select_related('portfolio__investor')
    audits = VaultAudit.objects.filter(vault=vault).order_by('-created_at')[:10]
    
    if request.method == 'POST':
        vault.name = request.POST.get('name', vault.name)
        vault.description = request.POST.get('description', vault.description)
        vault.total_capacity = Decimal(request.POST.get('total_capacity', vault.total_capacity))
        vault.is_active = request.POST.get('is_active', '') == 'on'
        vault.save()
        
        return redirect('admin_dashboard:vaults')
    
    context = {
        'vault': vault,
        'allocations': allocations,
        'recent_audits': audits,
        'active_tab': 'vaults'
    }
    return render(request, 'admin_dashboard/vaults/manage.html', context)

@staff_member_required
def security_scan_results(request):
    findings = request.GET.get('findings', '[]')
    try:
        findings = json.loads(findings)
    except json.JSONDecodeError:
        findings = []
        
    context = {
        'findings': findings,
        'active_tab': 'security'
    }
    return render(request, 'admin_dashboard/security/scan_results.html', context)

@staff_member_required
def security_event_detail(request, event_id):
    event = get_object_or_404(SecurityEvent, id=event_id)
    context = {
        'event': event,
        'active_tab': 'security'
    }
    return render(request, 'admin_dashboard/security/event_detail.html', context)

@staff_member_required
def approval_detail(request, approval_id):
    approval = get_object_or_404(ApprovalRequest, id=approval_id)
    
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'approve':
            approval.approve(request.user)
        elif action == 'reject':
            reason = request.POST.get('reason', '')
            approval.reject(request.user, reason)
        
        return redirect('admin_dashboard:approvals')
    
    context = {
        'approval': approval,
        'active_tab': 'approvals'
    }
    return render(request, 'admin_dashboard/approvals/detail.html', context)

@staff_member_required
def approvals_bulk_action(request):
    if request.method != 'POST':
        return redirect('admin_dashboard:approvals')
        
    ids = request.POST.getlist('ids[]')
    action = request.POST.get('action')
    reason = request.POST.get('reason', '')
    
    approvals = ApprovalRequest.objects.filter(id__in=ids)
    for approval in approvals:
        if action == 'approve':
            approval.approve(request.user)
        elif action == 'reject':
            approval.reject(request.user, reason)
            
    return redirect('admin_dashboard:approvals')