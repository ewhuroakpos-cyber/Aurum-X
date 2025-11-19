from django.http import HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from django.conf import settings
from django.template.loader import render_to_string
from django.template import TemplateDoesNotExist
from django.core.mail import EmailMessage
from datetime import datetime, timedelta
import json
import logging
from decimal import Decimal

from portfolios.models import Portfolio, Vault
from .models import InspectionRequest

logger = logging.getLogger(__name__)
from transactions.services import get_current_price
from .reports import generate_holdings_csv, generate_holdings_pdf

@login_required
def export_holdings(request, format='csv'):
    """Export holdings report in CSV or PDF format."""
    try:
        investor = request.user.investor
        portfolio = investor.portfolio
        allocations = portfolio.allocations.select_related('vault').all()
        current_price = Decimal(str(get_current_price()))
        
        # Calculate computed values for allocations
        for allocation in allocations:
            market_value = allocation.market_value
            cost_basis = allocation.amount * allocation.average_cost_per_ounce
            gain_loss = market_value - cost_basis
            gain_loss_percentage = (
                (market_value / cost_basis * 100) - 100
                if cost_basis > 0 else Decimal('0')
            )
            
            allocation.computed_market_value = market_value
            allocation.computed_cost_basis = cost_basis
            allocation.computed_gain_loss = gain_loss
            allocation.computed_gain_loss_percentage = gain_loss_percentage
        
        if format == 'csv':
            # Generate CSV
            content = generate_holdings_csv(portfolio, allocations, current_price)
            response = HttpResponse(content, content_type='text/csv')
            response['Content-Disposition'] = 'attachment; filename="holdings_report.csv"'
        else:
            # Generate PDF
            content = generate_holdings_pdf(portfolio, allocations, current_price)
            response = HttpResponse(content, content_type='application/pdf')
            response['Content-Disposition'] = 'attachment; filename="holdings_report.pdf"'
        
        return response
        
    except Exception as e:
        messages.error(request, f'Failed to generate report: {str(e)}')
        return redirect('dashboard:holdings')

@login_required
def vault_details(request, vault_id):
    """Detailed view of a specific vault."""
    vault = get_object_or_404(Vault, id=vault_id)
    investor = request.user.investor
    allocation = None
    
    try:
        if investor.portfolio:
            allocation = investor.portfolio.allocations.filter(vault=vault).first()
    except Portfolio.DoesNotExist:
        pass
    
    # Get recent audits
    recent_audits = vault.audits.order_by('-performed_at')[:5]
    
    # Get historical utilization
    historical_data = []
    audit_dates = recent_audits.values_list('performed_at', flat=True)
    for date in audit_dates:
        audit = recent_audits.get(performed_at=date)
        historical_data.append({
            'date': date.strftime('%Y-%m-%d'),
            'utilization': float(vault.utilization_percentage)
        })
    
    context = {
        'vault': vault,
        'allocation': allocation,
        'recent_audits': recent_audits,
        'historical_data': json.dumps(historical_data),
        'security_features': [
            {'name': '24/7 Armed Security', 'status': True},
            {'name': 'Biometric Access', 'status': True},
            {'name': 'Seismic Sensors', 'status': True},
            {'name': 'Environmental Control', 'status': True},
            {'name': 'Real-time Monitoring', 'status': True}
        ]
    }
    
    return render(request, 'dashboard/vault_details.html', context)

@login_required
def request_inspection(request):
    """Handle vault inspection requests."""
    if request.method == 'GET':
        # Render a standalone inspection request page as an alternative to the modal.
        vaults = Vault.objects.filter(is_active=True)
        contact_email = getattr(request.user, 'email', '')
        selected_vault_id = request.GET.get('vault_id')
        try:
            selected_vault_id = int(selected_vault_id) if selected_vault_id else None
        except Exception:
            selected_vault_id = None

        return render(request, 'dashboard/request_inspection.html', {
            'vaults': vaults,
            'contact_email': contact_email,
            'selected_vault_id': selected_vault_id,
        })

    # POST: handle form submission (existing behavior)
    vault_id = request.POST.get('vault_id')
    preferred_date = request.POST.get('preferred_date')
    notes = request.POST.get('notes', '')
    
    try:
        vault = Vault.objects.get(id=vault_id)
        investor = request.user.investor

        # Create inspection request
        inspection_date = None
        if preferred_date:
            try:
                inspection_date = datetime.strptime(preferred_date, '%Y-%m-%d').date()
            except Exception:
                inspection_date = None

        # Prefer a contact email from the form, but fall back to the authenticated user
        contact_email = request.POST.get('contact_email') or getattr(request.user, 'email', '')

        # Save the inspection request with the investor's contact email
        inspection_request = InspectionRequest.objects.create(
            vault=vault,
            investor=investor,
            contact_email=contact_email,  # Store email for future contact
            preferred_date=inspection_date,
            notes=notes,
        )

        messages.success(request, 'Inspection request submitted successfully. An administrator will contact you.')

    except Exception as e:
        messages.error(request, f'Failed to submit inspection request: {str(e)}')

    return redirect('dashboard:vaults')

@login_required
def vault_map(request):
    """Show interactive map of vault locations."""
    vaults = Vault.objects.filter(is_active=True)
    
    # Prepare vault data for map
    vault_data = []
    for vault in vaults:
        try:
            # Note: In a real implementation, you would store lat/long in the Vault model
            # For now, using hardcoded sample coordinates based on location
            coordinates = {
                'Switzerland': {'lat': 46.8182, 'lng': 8.2275},
                'Singapore': {'lat': 1.3521, 'lng': 103.8198},
                'Dubai': {'lat': 25.2048, 'lng': 55.2708},
                'London': {'lat': 51.5074, 'lng': -0.1278},
                'New York': {'lat': 40.7128, 'lng': -74.0060}
            }.get(vault.location, {'lat': 0, 'lng': 0})
            
            vault_data.append({
                'id': vault.id,
                'name': vault.name,
                'location': vault.location,
                'country': vault.country,
                'coordinates': coordinates,
                'total_capacity': float(vault.total_capacity),
                'utilization': float(vault.utilization_percentage)
            })
        except Exception:
            continue
    
    mapbox_token = getattr(settings, 'MAPBOX_TOKEN', '')
    context = {
        'vault_data': json.dumps(vault_data),
        'mapbox_token': mapbox_token,
        'mapbox_available': bool(mapbox_token)
    }
    
    return render(request, 'dashboard/vault_map.html', context)