from django.db import models
from django.utils import timezone
from .models import BlockedIP, SecurityEvent, SystemLog

class SecurityScanner:
    """Security scanner implementation"""
    def run_full_scan(self):
        """Run a comprehensive security scan"""
        findings = []
        threat_level = 'low'
        
        # Check for recent failed login attempts
        high_risk_attempts = SecurityEvent.objects.filter(
            event_type='failed_login',
            risk_level='high',
            created_at__gte=timezone.now() - timezone.timedelta(hours=1)
        ).count()
        
        if high_risk_attempts > 10:
            findings.append({
                'type': 'brute_force',
                'severity': 'high',
                'details': f'Detected {high_risk_attempts} failed login attempts in last hour'
            })
            threat_level = 'high'
            
        # Check for suspicious activity patterns
        suspicious_ips = SecurityEvent.objects.filter(
            created_at__gte=timezone.now() - timezone.timedelta(days=1)
        ).values('source_ip').annotate(
            event_count=models.Count('id')
        ).filter(event_count__gt=100)
        
        if suspicious_ips.exists():
            findings.append({
                'type': 'suspicious_ip',
                'severity': 'medium',
                'details': f'Found {suspicious_ips.count()} IPs with high activity'
            })
            threat_level = max(threat_level, 'medium')
            
        # Check for unauthorized access attempts
        unauthorized = SecurityEvent.objects.filter(
            event_type='unauthorized_access',
            created_at__gte=timezone.now() - timezone.timedelta(hours=24)
        ).count()
        
        if unauthorized > 0:
            findings.append({
                'type': 'unauthorized_access',
                'severity': 'high',
                'details': f'Detected {unauthorized} unauthorized access attempts'
            })
            threat_level = 'high'
            
        # Check API usage patterns
        api_errors = SystemLog.objects.filter(
            log_type='api_error',
            timestamp__gte=timezone.now() - timezone.timedelta(hours=1)
        ).count()
        
        if api_errors > 50:
            findings.append({
                'type': 'api_abuse',
                'severity': 'medium',
                'details': f'High rate of API errors: {api_errors} in last hour'
            })
            threat_level = max(threat_level, 'medium')
            
        # Check admin activity
        admin_actions = SystemLog.objects.filter(
            log_type='admin_action',
            timestamp__gte=timezone.now() - timezone.timedelta(hours=1)
        ).values('user').annotate(
            action_count=models.Count('id')
        ).filter(action_count__gt=100)
        
        if admin_actions.exists():
            findings.append({
                'type': 'unusual_admin_activity',
                'severity': 'medium',
                'details': 'Detected high frequency of admin actions'
            })
            threat_level = max(threat_level, 'medium')
            
        return {
            'findings': findings,
            'threat_level': threat_level,
            'scan_time': timezone.now()
        }