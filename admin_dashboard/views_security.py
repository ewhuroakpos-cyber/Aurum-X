from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib import messages
from django.http import JsonResponse
from django.utils import timezone
from .models import SecurityEvent, BlockedIP, SystemLog

@staff_member_required
def ip_blocks(request):
    """View to manage blocked IP addresses"""
    ip_blocks = BlockedIP.objects.select_related('added_by').order_by('-created_at')
    context = {
        'ip_blocks': ip_blocks,
        'active_tab': 'security'
    }
    return render(request, 'admin_dashboard/security/ip_blocks.html', context)

@staff_member_required
def add_ip_block(request):
    """Add a new IP block"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    
    ip_address = request.POST.get('ip_address')
    reason = request.POST.get('reason')
    
    if not ip_address or not reason:
        messages.error(request, 'IP address and reason are required.')
        return redirect('admin_dashboard:ip_blocks')
    
    # Create new IP block
    block = BlockedIP.objects.create(
        ip_address=ip_address,
        reason=reason,
        added_by=request.user
    )
    
    # Log the action
    SystemLog.objects.create(
        log_type='security_event',
        user=request.user,
        action='block_ip',
        details={
            'ip_address': ip_address,
            'reason': reason
        }
    )
    
    messages.success(request, f'IP address {ip_address} has been blocked.')
    return redirect('admin_dashboard:ip_blocks')

@staff_member_required
def remove_ip_block(request, block_id):
    """Remove an IP block"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    
    block = get_object_or_404(BlockedIP, id=block_id)
    ip_address = block.ip_address
    block.delete()
    
    # Log the action
    SystemLog.objects.create(
        log_type='security_event',
        user=request.user,
        action='unblock_ip',
        details={'ip_address': ip_address}
    )
    
    messages.success(request, f'IP address {ip_address} has been unblocked.')
    return redirect('admin_dashboard:ip_blocks')

@staff_member_required
def resolve_security_event(request, event_id):
    """Mark a security event as resolved"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    
    event = get_object_or_404(SecurityEvent, id=event_id)
    resolution_notes = request.POST.get('resolution_notes', '')
    
    if not resolution_notes:
        messages.error(request, 'Resolution notes are required.')
        return redirect('admin_dashboard:security_event_detail', event_id=event_id)
    
    event.is_resolved = True
    event.resolved_by = request.user
    event.resolved_at = timezone.now()
    event.resolution_notes = resolution_notes
    event.save()
    
    # Log the resolution
    SystemLog.objects.create(
        log_type='security_event',
        user=request.user,
        action='resolve_security_event',
        details={
            'event_id': event_id,
            'resolution_notes': resolution_notes
        }
    )
    
    messages.success(request, f'Security event #{event_id} has been marked as resolved.')
    return redirect('admin_dashboard:security_event_detail', event_id=event_id)