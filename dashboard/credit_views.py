from django.views.decorators.http import require_http_methods
from django.contrib.auth.decorators import login_required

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
                portfolio_value = investor.portfolio.total_value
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
        return render(request, 'dashboard/credit/index.html', context)
        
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
            portfolio_value = investor.portfolio.total_value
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