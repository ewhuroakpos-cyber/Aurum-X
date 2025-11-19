from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from decimal import Decimal
import json
import requests
import logging

# Import credit facility views
from .credit_views import credit_view, credit_apply, credit_history, credit_draw, credit_repay
from investors.models import Investor
from portfolios.services import update_portfolio_valuations

logger = logging.getLogger(__name__)
from django.db import DatabaseError
from portfolios.models import Portfolio, PortfolioAllocation, Vault, CreditFacility, VaultAudit
from transactions.models import Transaction
from transactions.services import get_current_price, get_price_with_metadata, generate_reference_number
from django.core.mail import send_mail
from django.conf import settings
# Import additional views implemented in separate module
from .vault_views import (
    export_holdings,
    vault_details,
    request_inspection,
    vault_map,
)

from .models import InspectionRequest
from django.contrib import messages


@login_required
def my_inspection_requests(request):
    """Allow a logged-in investor to see their inspection requests."""
    try:
        investor = Investor.objects.get(user=request.user)
    except Investor.DoesNotExist:
        messages.info(request, 'No investor profile found for your account.')
        return render(request, 'dashboard/my_inspection_requests.html', {'requests': []})

    qs = InspectionRequest.objects.filter(investor=investor).order_by('-created_at')
    # Also include requests created with their email but no linked investor
    if request.user.email:
        qs_unlinked = InspectionRequest.objects.filter(investor__isnull=True, contact_email__iexact=request.user.email)
        qs = qs.union(qs_unlinked).order_by('-created_at')

    return render(request, 'dashboard/my_inspection_requests.html', {'requests': qs})


@login_required
def investor_dashboard(request, investor_id=None):
    """Main investor dashboard view."""
    
    # Get or create investor profile for the logged-in user
    investor = None
    if investor_id:
        investor = get_object_or_404(Investor, id=investor_id)
        # Ensure user owns this investor
        if investor.user != request.user:
            investor = None
    
    # If no investor found, get or create one for the logged-in user
    if not investor:
        try:
            investor = Investor.objects.get(user=request.user)
        except Investor.DoesNotExist:
            # Create investor profile for the logged-in user
            investor = Investor.objects.create(
                user=request.user,
                name=f"{request.user.first_name} {request.user.last_name}".strip() or request.user.username,
                email=request.user.email,
                investor_type="individual",
                status="active",
                kyc_verified=False,
                aml_verified=False,
                country="",
                risk_tolerance="moderate"
            )
    
    # Get portfolio data from database
    portfolio = None
    try:
        portfolio = investor.portfolio
    except Portfolio.DoesNotExist:
        # Portfolio will be created automatically when first transaction is made
        portfolio = None
    
    # Get recent transactions from database (for this specific investor)
    recent_transactions = []
    if investor:
        recent_transactions = Transaction.objects.filter(
            investor=investor
        ).order_by('-created_at')[:10]
    
    # Get current gold price and metadata from service
    try:
        gold_price = float(get_current_price())
    except Exception as e:
        logger.error(f"Failed to get gold price: {e}")
        gold_price = float(get_current_price())  # Will use fallback price
    
    context = {
        'investor': investor,
        'portfolio': portfolio,
        'recent_transactions': recent_transactions,
        'gold_price': gold_price,
        'user': request.user,
    }
    
    return render(request, 'dashboard/investor_dashboard.html', context)


@require_http_methods(["GET"])
@login_required
def api_dashboard_data(request, investor_id):
    """API endpoint for dashboard data updates."""
    try:
        investor = get_object_or_404(Investor, id=investor_id, user=request.user)
        
        # Get portfolio data from database
        portfolio_data = None
        try:
            portfolio = investor.portfolio
            portfolio_data = {
                'total_value_usd': float(portfolio.total_value_usd),
                'total_holdings': float(portfolio.total_holdings),
                'unrealized_gain_loss': float(portfolio.unrealized_gain_loss),
                'realized_gain_loss': float(portfolio.realized_gain_loss),
                'total_return_percentage': portfolio.total_return_percentage,
                'allocations': []
            }
            
            # Get allocations from database
            for allocation in portfolio.allocations.all():
                portfolio_data['allocations'].append({
                    'vault_name': allocation.vault.name,
                    'amount': float(allocation.amount),
                    'percentage': float(allocation.percentage),
                    'current_value': float(allocation.current_value)
                })
                
        except Portfolio.DoesNotExist:
            portfolio_data = None
        
        # Get recent transactions from database
        recent_transactions = Transaction.objects.filter(
            investor=investor
        ).order_by('-created_at')[:5]
        
        transactions_data = []
        for tx in recent_transactions:
            transactions_data.append({
                'id': tx.id,
                'transaction_type': tx.transaction_type,
                'transaction_type_display': tx.get_transaction_type_display(),
                'amount': float(tx.amount),
                'price_per_ounce': float(tx.price_per_ounce),
                'total_value': float(tx.total_value),
                'status': tx.status,
                'status_display': tx.get_status_display(),
                'created_at': tx.created_at.isoformat(),
                'reference_number': tx.reference_number
            })
        
        return JsonResponse({
            'investor': {
                'id': investor.id,
                'name': investor.name,
                'email': investor.email,
                'investor_type': investor.investor_type,
                'status': investor.status,
                'total_portfolio_value': float(investor.total_portfolio_value)
            },
            'portfolio': portfolio_data,
            'recent_transactions': transactions_data,
            'gold_price': 1755.20
        })
        
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@require_http_methods(["POST"])
@csrf_exempt
def update_gold_price(request):
    """Update portfolios with latest gold price from price service."""
    try:
        # Get current price and metadata from service
        price, metadata = get_price_with_metadata()
        new_gold_price = float(price)
        
        # Update all portfolios based on new gold price
        portfolios_updated = 0
        for portfolio in Portfolio.objects.all():
            if portfolio.total_holdings > 0 and portfolio.average_cost_per_ounce > 0:
                # Calculate new total value
                new_total_value = portfolio.total_holdings * new_gold_price
                
                # Calculate unrealized gain/loss
                cost_basis = portfolio.total_holdings * portfolio.average_cost_per_ounce
                unrealized_gain_loss = new_total_value - cost_basis
                
                # Update portfolio
                portfolio.total_value_usd = new_total_value
                portfolio.unrealized_gain_loss = unrealized_gain_loss
                portfolio.save()
                
                portfolios_updated += 1
        
        response_data = {
            'success': True,
            'gold_price': new_gold_price,
            'portfolios_updated': portfolios_updated
        }
        
        # Include metadata if available
        if metadata:
            response_data['price_metadata'] = metadata
            
        return JsonResponse(response_data)
        
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@login_required
def holdings_view(request):
    """Holdings management view"""
    # Get investor for logged-in user
    try:
        investor = Investor.objects.get(user=request.user)
    except Investor.DoesNotExist:
        # Create investor if doesn't exist
        investor = Investor.objects.create(
            user=request.user,
            name=f"{request.user.first_name} {request.user.last_name}",
            email=request.user.email,
            investor_type="individual",
            status="active"
        )
    
    # Update all portfolio valuations with current market prices
    update_portfolio_valuations()
    
    # Get updated portfolio
    portfolio = investor.portfolio if hasattr(investor, 'portfolio') else None

    allocations = []
    total_allocations = 0
    current_gold_price = Decimal(str(get_current_price()))
    
    if portfolio:
        # Get all allocations with vault info
        allocations = list(portfolio.allocations.select_related('vault').all())
        total_allocations = len(allocations)
        
        # Calculate current values and gains/losses for each allocation
        for allocation in allocations:
            # Get market value from property
            market_value = allocation.market_value
            # Calculate gain/loss
            cost_basis = allocation.amount * allocation.average_cost_per_ounce
            gain_loss = market_value - cost_basis
            gain_loss_percentage = (
                (market_value / cost_basis * 100) - 100
                if cost_basis > 0 else Decimal('0')
            )
            
            # Store computed values as attributes for template access
            allocation.computed_market_value = market_value
            allocation.computed_cost_basis = cost_basis
            allocation.computed_gain_loss = gain_loss
            allocation.computed_gain_loss_percentage = gain_loss_percentage
        
        # Sort allocations by amount in descending order
        allocations.sort(key=lambda x: x.amount, reverse=True)
        
        # Recalculate percentages based on total holdings
        total_holdings = sum(a.amount for a in allocations)
        if total_holdings > 0:
            for allocation in allocations:
                allocation.percentage = (allocation.amount / total_holdings * 100)

    # Prepare arrays for charting
    allocation_labels = [a.vault.name for a in allocations]
    allocation_percentages = [float(a.percentage) for a in allocations]
    
    # Get all transactions and pending transactions separately
    all_transactions = Transaction.objects.filter(
        investor=investor
    ).order_by('-created_at')[:10]  # Show last 10 transactions

    # Attach applied vault info (if any) to each transaction for template display
    for tx in all_transactions:
        try:
            tx.applied_vault = tx.application.vault.name if tx.application and tx.application.vault else None
        except Exception:
            tx.applied_vault = None
    
    pending_transactions = Transaction.objects.filter(
        investor=investor,
        transaction_type='buy',
        status='pending'
    ).order_by('-created_at')

    context = {
        'investor': investor,
        'portfolio': portfolio,
        'allocations': allocations,
        'total_allocations': total_allocations,
        'allocation_labels': allocation_labels,
        'allocation_percentages': allocation_percentages,
        'pending_transactions': pending_transactions,
        'transactions': all_transactions,  # Add all transactions to context
    }
    
    return render(request, 'dashboard/holdings.html', context)


@login_required
def vaults_view(request):
    """Vaults view"""
    investor, created = Investor.objects.get_or_create(
        user=request.user,
        defaults={
            'name': f"{request.user.first_name} {request.user.last_name}",
            'email': request.user.email,
            'investor_type': 'individual',
            'status': 'active'
        }
    )
    portfolio = investor.portfolio if hasattr(investor, 'portfolio') else None

    # Fetch all active vaults and the investor's allocations per vault
    vaults = Vault.objects.filter(is_active=True).order_by('name')

    allocations_by_vault = {}
    if portfolio:
        for allocation in portfolio.allocations.select_related('vault').all():
            allocations_by_vault[allocation.vault_id] = allocation

    # Pair vaults with the investor's allocation (if any)
    vault_cards = [
        {
            'vault': v,
            'allocation': allocations_by_vault.get(v.id)
        }
        for v in vaults
    ]

    # Compute simple aggregate metrics for header cards
    total_vaults = vaults.count()
    if total_vaults:
        avg_utilization = sum(float(v.utilization_percentage or 0) for v in vaults) / total_vaults
    else:
        avg_utilization = 0.0

    context = {
        'investor': investor,
        'portfolio': portfolio,
        'vaults': vaults,
        'vault_cards': vault_cards,
        'total_vaults': total_vaults,
        'avg_utilization': avg_utilization,
    }

    return render(request, 'dashboard/vaults.html', context)


@login_required
def audits_view(request):
    """Audits view"""
    investor, created = Investor.objects.get_or_create(
        user=request.user,
        defaults={
            'name': f"{request.user.first_name} {request.user.last_name}",
            'email': request.user.email,
            'investor_type': 'individual',
            'status': 'active'
        }
    )
    
    # Latest audits across all vaults (guard if migrations pending)
    recent_audits = []
    total_audits = 0
    try:
        recent_audits = list(VaultAudit.objects.select_related('vault').all()[:10])
        total_audits = VaultAudit.objects.count()
    except DatabaseError:
        recent_audits = []
        total_audits = 0

    context = {
        'investor': investor,
        'recent_audits': recent_audits,
        'total_audits': total_audits,
    }
    
    return render(request, 'dashboard/audits.html', context)


@login_required
def trading_view(request):
    """Trading view"""
    investor, created = Investor.objects.get_or_create(
        user=request.user,
        defaults={
            'name': f"{request.user.first_name} {request.user.last_name}",
            'email': request.user.email,
            'investor_type': 'individual',
            'status': 'active'
        }
    )
    recent_transactions = Transaction.objects.filter(investor=investor).order_by('-created_at')[:10]
    
    context = {
        'investor': investor,
        'recent_transactions': recent_transactions,
    }
    
    return render(request, 'dashboard/trading.html', context)


@login_required
def transactions_view(request):
    """List user's transactions and uploaded proof links."""
    investor, created = Investor.objects.get_or_create(
        user=request.user,
        defaults={
            'name': f"{request.user.first_name} {request.user.last_name}",
            'email': request.user.email,
            'investor_type': 'individual',
            'status': 'active'
        }
    )
    transactions_qs = Transaction.objects.filter(investor=investor).order_by('-created_at')
    context = {
        'investor': investor,
        'transactions': transactions_qs,
    }
    return render(request, 'dashboard/transactions.html', context)


# @login_required
# def credit_view(request):
#     """Credit line view"""
#     investor, created = Investor.objects.get_or_create(
#         user=request.user,
#         defaults={
#             'name': f"{request.user.first_name} {request.user.last_name}",
#             'email': request.user.email,
#             'investor_type': 'individual',
#             'status': 'active'
#         }
#     )
    
#     # Get or initialize credit facility for investor (guard if migrations pending)
#     try:
#         credit = investor.credit_facility  # type: ignore[attr-defined]
#     except (CreditFacility.DoesNotExist, DatabaseError, AttributeError):
#         credit = None

#     portfolio = investor.portfolio if hasattr(investor, 'portfolio') else None
#     utilization_pct = None
#     if credit and credit.total_limit_usd and credit.total_limit_usd > 0:
#         utilization_pct = float((credit.used_amount_usd / credit.total_limit_usd) * 100)

#     context = {
#         'investor': investor,
#         'credit': credit,
#         'portfolio': portfolio,
#         'utilization_pct': utilization_pct,
#     }
    
#     return render(request, 'dashboard/credit.html', context)

# Credit-related views
@login_required
def credit_view(request):
    """Main credit facility view showing current status and options."""
    try:
        investor = Investor.objects.get(user=request.user)
        facilities = CreditFacility.objects.filter(investor=investor).order_by('-created_at')
        active_facility = facilities.filter(status='active').first()
        
        # Get portfolio value for credit limit calculation
        portfolio_value = 0
        try:
            if investor.portfolio:
                portfolio_value = investor.portfolio.total_value_usd
        except Portfolio.DoesNotExist:
            pass
        
        # Calculate maximum available credit (70% of portfolio value)
        max_credit = Decimal('0.70') * Decimal(str(portfolio_value))
        
        context = {
            'active_facility': active_facility,
            'facilities': facilities,
            'portfolio_value': portfolio_value,
            'max_credit': max_credit,
            'investor': investor
        }
        return render(request, 'dashboard/credit.html', context)
        
    except Investor.DoesNotExist:
        messages.error(request, 'No investor profile found.')
        return redirect('dashboard:dashboard')

@login_required
def credit_apply(request):
    """Handle new credit facility applications."""
    if request.method == 'POST':
        try:
            investor = Investor.objects.get(user=request.user)
            
            # Check if investor already has an active facility
            if CreditFacility.objects.filter(investor=investor, status='active').exists():
                messages.error(request, 'You already have an active credit facility.')
                return redirect('dashboard:credit')
            
            # Validate requested amount
            amount = Decimal(request.POST.get('amount', '0'))
            portfolio_value = investor.portfolio.total_value_usd
            max_credit = Decimal('0.70') * Decimal(str(portfolio_value))
            
            if amount <= 0 or amount > max_credit:
                messages.error(request, f'Invalid credit amount. Maximum available credit is {max_credit:,.2f}.')
                return redirect('dashboard:credit')
            
            # Create new facility
            facility = CreditFacility.objects.create(
                investor=investor,
                credit_limit=amount,
                interest_rate=Decimal('0.08'),  # 8% APR
                status='pending',
                purpose=request.POST.get('purpose', ''),
                term_months=12
            )
            
            messages.success(request, 'Credit facility application submitted successfully.')
            return redirect('dashboard:credit')
            
        except (Investor.DoesNotExist, Portfolio.DoesNotExist):
            messages.error(request, 'No investor profile or portfolio found.')
            return redirect('dashboard:dashboard')
        except ValueError:
            messages.error(request, 'Invalid amount specified.')
            return redirect('dashboard:credit')
    
    return render(request, 'dashboard/credit/apply.html')

@login_required
def credit_history(request):
    """View credit facility history and transactions."""
    try:
        investor = Investor.objects.get(user=request.user)
        facilities = CreditFacility.objects.filter(investor=investor).order_by('-created_at')
        
        context = {
            'facilities': facilities,
            'investor': investor
        }
        return render(request, 'dashboard/credit/history.html', context)
        
    except Investor.DoesNotExist:
        messages.error(request, 'No investor profile found.')
        return redirect('dashboard:dashboard')

@login_required
@require_http_methods(["POST"])
def credit_draw(request):
    """Handle credit facility drawdowns."""
    try:
        investor = Investor.objects.get(user=request.user)
        facility = get_object_or_404(CreditFacility, 
                                   investor=investor, 
                                   status='active')
        
        amount = Decimal(request.POST.get('amount', '0'))
        
        # Validate draw amount
        if amount <= 0 or amount > facility.available_credit:
            return JsonResponse({
                'status': 'error',
                'message': f'Invalid draw amount. Available credit is {facility.available_credit:,.2f}.'
            })
        
        # Record the drawdown
        facility.current_balance += amount
        facility.save()
        
        # Create transaction record
        Transaction.objects.create(
            investor=investor,
            transaction_type='credit_draw',
            amount=amount,
            status='completed',
            reference=generate_reference_number(),
            description=f'Credit facility drawdown of {amount:,.2f}'
        )
        
        return JsonResponse({
            'status': 'success',
            'message': 'Drawdown processed successfully.',
            'new_balance': str(facility.current_balance),
            'available_credit': str(facility.available_credit)
        })
        
    except (Investor.DoesNotExist, ValueError, DatabaseError) as e:
        return JsonResponse({
            'status': 'error',
            'message': str(e)
        }, status=400)

@login_required
@require_http_methods(["POST"])
def credit_repay(request):
    """Handle credit facility repayments."""
    try:
        investor = Investor.objects.get(user=request.user)
        facility = get_object_or_404(CreditFacility, 
                                   investor=investor,
                                   status__in=['active', 'overdue'])
        
        amount = Decimal(request.POST.get('amount', '0'))
        
        # Validate repayment amount
        if amount <= 0 or amount > facility.current_balance:
            return JsonResponse({
                'status': 'error',
                'message': f'Invalid repayment amount. Current balance is {facility.current_balance:,.2f}.'
            })
        
        # Process the repayment
        facility.current_balance -= amount
        if facility.current_balance == 0:
            facility.status = 'active'
        facility.save()
        
        # Create transaction record
        Transaction.objects.create(
            investor=investor,
            transaction_type='credit_repayment',
            amount=amount,
            status='completed',
            reference=generate_reference_number(),
            description=f'Credit facility repayment of {amount:,.2f}'
        )
        
        return JsonResponse({
            'status': 'success',
            'message': 'Repayment processed successfully.',
            'new_balance': str(facility.current_balance),
            'available_credit': str(facility.available_credit)
        })
        
    except (Investor.DoesNotExist, ValueError, DatabaseError) as e:
        return JsonResponse({
            'status': 'error',
            'message': str(e)
        }, status=400)


@login_required
def credit_limit(request):
    """View current credit limit and eligibility."""
    try:
        investor = Investor.objects.get(user=request.user)

        # Fetch active or pending facility (latest if multiple)
        facility = CreditFacility.objects.filter(
            investor=investor
        ).order_by('-created_at').first()

        portfolio_value = investor.portfolio.total_value_usd
        max_credit = Decimal('0.70') * Decimal(str(portfolio_value))

        context = {
            'facility': facility,
            'investor': investor,
            'portfolio_value': portfolio_value,
            'max_credit': max_credit
        }

        return render(request, 'dashboard/credit/limit.html', context)

    except Investor.DoesNotExist:
        messages.error(request, 'No investor profile found.')
        return redirect('dashboard:dashboard')



@login_required
def research_view(request):
    """Research view"""
    investor, created = Investor.objects.get_or_create(
        user=request.user,
        defaults={
            'name': f"{request.user.first_name} {request.user.last_name}",
            'email': request.user.email,
            'investor_type': 'individual',
            'status': 'active'
        }
    )
    
    context = {
        'investor': investor,
    }
    
    return render(request, 'dashboard/research.html', context)


@login_required
@login_required
def transfer_holdings_view(request):
    """Handle vault-to-vault transfers."""
    try:
        investor = Investor.objects.get(user=request.user)
    except Investor.DoesNotExist:
        messages.error(request, 'Investor profile not found.')
        return redirect('dashboard:holdings')
    
    if request.method == 'POST':
        # Get form data
        source_vault_id = request.POST.get('source_vault')
        destination_vault_id = request.POST.get('destination_vault')
        amount = Decimal(request.POST.get('amount', '0'))
        
        try:
            # Validate source and destination vaults
            source_vault = Vault.objects.get(id=source_vault_id)
            destination_vault = Vault.objects.get(id=destination_vault_id)
            
            # Check if investor has enough holdings in source vault
            source_allocation = investor.portfolio.allocations.get(vault=source_vault)
            if source_allocation.amount < amount:
                messages.error(request, 'Insufficient holdings in source vault.')
                return redirect('dashboard:transfer_holdings')
            
            # Create transfer transaction
            transaction = Transaction.objects.create(
                investor=investor,
                transaction_type='transfer',
                amount=amount,
                source_vault=source_vault,
                destination_vault=destination_vault,
                status='completed'
            )
            
            # Apply the transfer
            transaction.apply_to_portfolio()
            
            messages.success(request, f'Successfully transferred {amount} oz from {source_vault.name} to {destination_vault.name}.')
            return redirect('dashboard:holdings')
            
        except Exception as e:
            messages.error(request, f'Transfer failed: {str(e)}')
            return redirect('dashboard:transfer_holdings')
    
    # GET request - show transfer form
    try:
        portfolio = investor.portfolio
        allocations = portfolio.allocations.select_related('vault').all()
        vaults = Vault.objects.filter(is_active=True)
        
        context = {
            'allocations': allocations,
            'vaults': vaults,
        }
        return render(request, 'dashboard/transfer.html', context)
    
    except Exception as e:
        messages.error(request, f'Failed to load transfer form: {str(e)}')
        return redirect('dashboard:holdings')

@login_required
def allocate_holdings_view(request):
    """Handle vault allocation updates."""
    try:
        investor = Investor.objects.get(user=request.user)
    except Investor.DoesNotExist:
        messages.error(request, 'Investor profile not found.')
        return redirect('dashboard:holdings')
    
    if request.method == 'POST':
        try:
            portfolio = investor.portfolio
            current_allocations = portfolio.allocations.all()
            
            # Process existing allocations
            for allocation in current_allocations:
                new_amount = Decimal(request.POST.get(f'allocation_{allocation.vault.id}', '0'))
                if new_amount != allocation.amount:
                    # Create transfer transaction if needed
                    if new_amount > allocation.amount:
                        # Allocation increase - transfer from unallocated
                        Transaction.objects.create(
                            investor=investor,
                            transaction_type='transfer',
                            amount=new_amount - allocation.amount,
                            source_vault=Vault.objects.get(name='Unallocated'),
                            destination_vault=allocation.vault,
                            status='completed'
                        ).apply_to_portfolio()
                    else:
                        # Allocation decrease - transfer to unallocated
                        Transaction.objects.create(
                            investor=investor,
                            transaction_type='transfer',
                            amount=allocation.amount - new_amount,
                            source_vault=allocation.vault,
                            destination_vault=Vault.objects.get(name='Unallocated'),
                            status='completed'
                        ).apply_to_portfolio()
            
            # Process new allocation if any
            new_vault_id = request.POST.get('new_vault')
            new_amount = Decimal(request.POST.get('new_amount', '0'))
            if new_vault_id and new_amount > 0:
                new_vault = Vault.objects.get(id=new_vault_id)
                Transaction.objects.create(
                    investor=investor,
                    transaction_type='transfer',
                    amount=new_amount,
                    source_vault=Vault.objects.get(name='Unallocated'),
                    destination_vault=new_vault,
                    status='completed'
                ).apply_to_portfolio()
            
            messages.success(request, 'Holdings allocation updated successfully.')
            return redirect('dashboard:holdings')
            
        except Exception as e:
            messages.error(request, f'Failed to update allocations: {str(e)}')
            return redirect('dashboard:allocate_holdings')
    
    # GET request - show allocation form
    try:
        portfolio = investor.portfolio
        allocations = portfolio.allocations.select_related('vault').all()
        # Get vaults not currently allocated
        allocated_vault_ids = allocations.values_list('vault_id', flat=True)
        available_vaults = Vault.objects.filter(is_active=True).exclude(id__in=allocated_vault_ids)
        
        context = {
            'allocations': allocations,
            'available_vaults': available_vaults,
        }
        return render(request, 'dashboard/allocate.html', context)
    
    except Exception as e:
        messages.error(request, f'Failed to load allocation form: {str(e)}')
        return redirect('dashboard:holdings')

@login_required
def settings_view(request):
    """Settings view"""
    investor, created = Investor.objects.get_or_create(
        user=request.user,
        defaults={
            'name': f"{request.user.first_name} {request.user.last_name}",
            'email': request.user.email,
            'investor_type': 'individual',
            'status': 'active'
        }
    )
    # Handle form submission to update profile and preferred language
    if request.method == 'POST':
        success = True
        messages = []
        
        # Update basic user fields
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        email = request.POST.get('email', '').strip()
        phone = request.POST.get('phone_number', '').strip()
        country = request.POST.get('country', '').strip()
        preferred_language = request.POST.get('preferred_language', '').strip()
        notifications_enabled = request.POST.get('notifications_enabled') == 'on'
        two_factor_enabled = request.POST.get('two_factor_enabled') == 'on'

        # Update Django User
        try:
            user = request.user
            if first_name:
                user.first_name = first_name
            if last_name:
                user.last_name = last_name
            if email and email != user.email:
                # Check if email is available
                if not User.objects.filter(email=email).exclude(id=user.id).exists():
                    user.email = email
                else:
                    success = False
                    messages.append('Email address is already in use')
            user.save()
        except Exception as e:
            success = False
            messages.append(f'Failed to update user profile: {str(e)}')
            logger.error(f'Error updating user profile: {str(e)}')

        # Update investor fields
        try:
            if phone:
                investor.phone = phone
            if country:
                investor.country = country
            if preferred_language:
                investor.preferred_language = preferred_language
            investor.notifications_enabled = notifications_enabled
            investor.two_factor_enabled = two_factor_enabled
            investor.save()
        except Exception as e:
            success = False
            messages.append(f'Failed to update investor profile: {str(e)}')
            logger.error(f'Error updating investor profile: {str(e)}')

    context = {
        'investor': investor,
        'user': request.user,
        'countries': [
            'United States', 'United Kingdom', 'Germany', 'France', 'Spain',
            'Italy', 'Switzerland', 'Singapore', 'Hong Kong', 'Japan',
            'Australia', 'Canada', 'UAE', 'Saudi Arabia'
        ],
        'languages': [
            {'code': 'en', 'name': 'English'},
            {'code': 'es', 'name': 'Español'},
            {'code': 'de', 'name': 'Deutsch'},
            {'code': 'fr', 'name': 'Français'},
            {'code': 'it', 'name': 'Italiano'},
            {'code': 'zh', 'name': '中文'},
            {'code': 'ja', 'name': '日本語'},
            {'code': 'ar', 'name': 'العربية'}
        ]
    }

    return render(request, 'dashboard/settings.html', context)


@login_required
def add_holdings_view(request):
    """Create a buy transaction request (pending) with proof of payment.
    Admin will confirm and the portfolio will be updated on confirmation.
    Price per ounce is auto-filled from the system price (no user input).
    """
    investor, _ = Investor.objects.get_or_create(
        user=request.user,
        defaults={
            'name': f"{request.user.first_name} {request.user.last_name}",
            'email': request.user.email,
            'investor_type': 'individual',
            'status': 'active'
        }
    )

    # Ensure portfolio exists
    portfolio = getattr(investor, 'portfolio', None)
    if portfolio is None:
        portfolio = Portfolio.objects.create(investor=investor)

    if request.method == 'GET':
        vaults = Vault.objects.filter(is_active=True).order_by('name')
        current_price = float(get_current_price())
        return render(request, 'dashboard/add_holdings.html', {
            'investor': investor,
            'current_price': current_price,
            'portfolio': portfolio,
            'vaults': vaults,
        })

    # POST handling
    try:
        vault_id = int(request.POST.get('vault_id'))
        amount_oz = Decimal(request.POST.get('amount_oz', '0'))
        # Price per ounce is determined by system (no user input)
        price_per_ounce = get_current_price()
        payment_method = request.POST.get('payment_method', 'wire_transfer')
        notes = request.POST.get('notes', '')

        if amount_oz <= 0:
            return render(request, 'dashboard/add_holdings.html', {
                'investor': investor,
                'portfolio': portfolio,
                'vaults': Vault.objects.filter(is_active=True).order_by('name'),
                'error': 'Amount must be greater than zero.'
            })

        vault = Vault.objects.get(id=vault_id)

        # Create a pending transaction request (admin will confirm)
        tx = Transaction.objects.create(
            investor=investor,
            transaction_type='buy',
            status='pending',
            reference_number=generate_reference_number(),
            amount=amount_oz,
            price_per_ounce=price_per_ounce,
            total_value=amount_oz * price_per_ounce,
            destination_vault=vault.name,
            payment_method=payment_method,
            notes=notes,
        )

        # Require proof of payment upload and validate file
        proof_file = request.FILES.get('proof') if hasattr(request, 'FILES') else None
        if not proof_file:
            return render(request, 'dashboard/add_holdings.html', {
                'investor': investor,
                'portfolio': portfolio,
                'vaults': Vault.objects.filter(is_active=True).order_by('name'),
                'error': 'Proof of payment is required to submit a holdings request.'
            })

        # Basic validation: file type and size (max 5 MB)
        allowed_types = ('image/jpeg', 'image/png', 'application/pdf')
        max_size = 5 * 1024 * 1024
        content_type = getattr(proof_file, 'content_type', None)
        if content_type not in allowed_types:
            return render(request, 'dashboard/add_holdings.html', {
                'investor': investor,
                'portfolio': portfolio,
                'vaults': Vault.objects.filter(is_active=True).order_by('name'),
                'error': 'Unsupported proof file type. Allowed: JPG, PNG, PDF.'
            })
        if proof_file.size > max_size:
            return render(request, 'dashboard/add_holdings.html', {
                'investor': investor,
                'portfolio': portfolio,
                'vaults': Vault.objects.filter(is_active=True).order_by('name'),
                'error': 'Proof file too large. Max size is 5 MB.'
            })

        TransactionDocument = None
        try:
            from transactions.models import TransactionDocument
            TransactionDocument.objects.create(
                transaction=tx,
                document_type='transfer_proof',
                title='Proof of Payment',
                file=proof_file
            )
        except Exception:
            # If documents cannot be saved, continue — admin can request documents later
            pass

        # Notify admins of new pending transaction (if ADMINS configured)
        try:
            admin_emails = [e for _n, e in getattr(settings, 'ADMINS', [])]
            if admin_emails:
                subject = f"New holdings request #{tx.id} — {investor.name}"
                message = (
                    f"Investor: {investor.name} ({investor.email})\n"
                    f"Amount: {tx.amount} oz @ ${tx.price_per_ounce} / oz\n"
                    f"Vault: {tx.destination_vault}\n"
                    f"Payment method: {tx.payment_method}\n"
                    f"Please review the transaction in the admin site.")
                send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, admin_emails, fail_silently=True)
        except Exception:
            pass

        return render(request, 'dashboard/add_holdings_success.html', {
            'investor': investor,
            'portfolio': portfolio,
            'transaction': tx,
        })
    except Exception as e:
        vaults = Vault.objects.filter(is_active=True).order_by('name')
        return render(request, 'dashboard/add_holdings.html', {
            'investor': investor,
            'portfolio': portfolio,
            'vaults': vaults,
            'error': str(e)
        })
