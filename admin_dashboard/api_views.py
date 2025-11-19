from django.http import JsonResponse
from django.contrib.admin.views.decorators import staff_member_required
from django.utils import timezone
from django.core.cache import cache
from django.conf import settings
from .models import SecurityEvent, SystemLog, SystemMetric, BlockedIP
from .security import SecurityScanner
import json

@staff_member_required
def run_security_scan(request):
    """Run a comprehensive security scan of the system"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
        
    scanner = SecurityScanner()
    scan_results = scanner.run_full_scan()
    
    # Log the scan
    SystemLog.objects.create(
        log_type='security_scan',
        user=request.user,
        action='run_scan',
        details={'findings': scan_results['findings']}
    )
    
    return JsonResponse({
        'status': 'success',
        'findings': scan_results['findings'],
        'scan_time': timezone.now().isoformat(),
        'threat_level': scan_results['threat_level']
    })

@staff_member_required
def resolve_security_event(request, event_id):
    """Mark a security event as resolved"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
        
    try:
        event = SecurityEvent.objects.get(id=event_id)
        event.resolved = True
        event.resolved_by = request.user
        event.resolved_at = timezone.now()
        event.resolution_notes = request.POST.get('notes', '')
        event.save()
        
        SystemLog.objects.create(
            log_type='security_event',
            user=request.user,
            action='resolve_event',
            details={'event_id': event_id}
        )
        
        return JsonResponse({'status': 'success'})
    except SecurityEvent.DoesNotExist:
        return JsonResponse({'error': 'Event not found'}, status=404)

@staff_member_required
def block_ip(request):
    """Block an IP address"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
        
    ip_address = request.POST.get('ip_address')
    if not ip_address:
        return JsonResponse({'error': 'IP address required'}, status=400)
        
    blocked = BlockedIP.objects.create(
        ip_address=ip_address,
        blocked_by=request.user,
        reason=request.POST.get('reason', 'Manual block via security center')
    )
    
    # Add to cache for quick lookups
    cache.set(f'blocked_ip_{ip_address}', True, timeout=None)
    
    SystemLog.objects.create(
        log_type='security_event',
        user=request.user,
        action='block_ip',
        details={'ip': ip_address}
    )
    
    return JsonResponse({'status': 'success'})

@staff_member_required
def emergency_lockdown(request):
    """Activate emergency lockdown mode"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
        
    # Set lockdown flag
    cache.set('emergency_lockdown', True, timeout=None)
    
    # Log all current sessions out
    Session.objects.all().delete()
    
    # Create security event
    SecurityEvent.objects.create(
        event_type='emergency_lockdown',
        risk_level='critical',
        user=request.user,
        details={
            'reason': request.POST.get('reason', 'Manual emergency lockdown'),
            'ip': request.META.get('REMOTE_ADDR')
        }
    )
    
    SystemLog.objects.create(
        log_type='security_event',
        user=request.user,
        action='emergency_lockdown',
        details={'reason': request.POST.get('reason')}
    )
    
    return JsonResponse({'status': 'success'})

@staff_member_required
def force_logout(request):
    """Force logout all non-admin users"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
        
    # Delete all non-admin sessions
    non_admin_sessions = Session.objects.exclude(
        session_key__in=User.objects.filter(is_staff=True).values_list('session_key', flat=True)
    )
    count = non_admin_sessions.count()
    non_admin_sessions.delete()
    
    SystemLog.objects.create(
        log_type='security_event',
        user=request.user,
        action='force_logout',
        details={'sessions_terminated': count}
    )
    
    return JsonResponse({
        'status': 'success',
        'sessions_terminated': count
    })