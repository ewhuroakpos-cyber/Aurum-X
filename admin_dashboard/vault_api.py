# Standard library imports
import json
from decimal import Decimal

# Django imports
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.admin.views.decorators import staff_member_required
from django.views.decorators.http import require_http_methods
from django.utils import timezone

# Model imports
from portfolios.models import Vault, VaultAudit


@staff_member_required
@require_http_methods(["POST"])
def vault_action(request):
    """Handle various vault actions: emergency stop, maintenance mode, sync"""
    action = request.POST.get('action')
    vault_id = request.POST.get('vault_id')
    
    if not action:
        return JsonResponse({'error': 'Action required'}, status=400)
        
    try:
        if vault_id:
            vault = get_object_or_404(Vault, id=vault_id)
            if action == 'emergency_stop':
                vault.is_active = False
                vault.status = 'emergency_stop'
                _audit_vault(vault, request.user, 'emergency_stop', 'Emergency stop activated')
            elif action == 'maintenance':
                vault.is_active = False
                vault.status = 'maintenance'
                _audit_vault(vault, request.user, 'maintenance', 'Maintenance mode activated')
            elif action == 'activate':
                vault.is_active = True
                vault.status = 'active'
                _audit_vault(vault, request.user, 'activate', 'Vault activated')
            vault.save()
        else:
            # Global actions affecting all vaults
            if action == 'sync_all':
                vaults = Vault.objects.all()
                for vault in vaults:
                    _audit_vault(vault, request.user, 'sync', 'Global vault sync initiated')
                return JsonResponse({'message': 'Sync initiated for all vaults'})
            elif action == 'emergency_all':
                Vault.objects.all().update(is_active=False, status='emergency_stop')
                return JsonResponse({'message': 'Emergency stop activated for all vaults'})
                
        return JsonResponse({'message': f'Vault action {action} completed successfully'})
        
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@staff_member_required
@require_http_methods(["POST"])
def update_vault_settings(request):
    """Update vault settings"""
    try:
        data = json.loads(request.body)
        vault_id = data.get('vault_id')
        vault = get_object_or_404(Vault, id=vault_id)
        
        # Update basic settings
        if 'name' in data:
            vault.name = data['name']
        if 'location' in data:
            vault.location = data['location']
        if 'monthly_storage_fee_per_ounce' in data:
            vault.monthly_storage_fee_per_ounce = Decimal(data['monthly_storage_fee_per_ounce'])
        if 'total_capacity' in data:
            vault.total_capacity = Decimal(data['total_capacity'])
        if 'insurance_covered' in data:
            vault.insurance_covered = data['insurance_covered']
            
        vault.save()
        _audit_vault(vault, request.user, 'update_settings', 'Vault settings updated')
        
        return JsonResponse({
            'message': 'Vault settings updated successfully',
            'vault': {
                'id': vault.id,
                'name': vault.name,
                'location': vault.location,
                'monthly_storage_fee_per_ounce': str(vault.monthly_storage_fee_per_ounce),
                'total_capacity': str(vault.total_capacity),
                'insurance_covered': vault.insurance_covered,
                'is_active': vault.is_active,
                'status': vault.status
            }
        })
        
    except Vault.DoesNotExist:
        return JsonResponse({'error': 'Vault not found'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@staff_member_required
@require_http_methods(["POST"])
def run_vault_security_scan(request):
    """Run a security scan on specified vault"""
    vault_id = request.POST.get('vault_id')
    
    try:
        vault = get_object_or_404(Vault, id=vault_id)
        # In a real implementation, this would trigger actual security scanning
        _audit_vault(vault, request.user, 'security_scan', 'Security scan initiated')
        return JsonResponse({
            'message': 'Security scan initiated',
            'vault_id': vault.id,
            'scan_time': timezone.now().isoformat()
        })
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


def _audit_vault(vault, user, action_type, description):
    """Create an audit log entry for vault actions"""
    VaultAudit.objects.create(
        vault=vault,
        action_type=action_type,
        description=description,
        performed_by=user,
        timestamp=timezone.now()
    )