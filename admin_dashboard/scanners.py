from django.utils import timezone
from .models import SecurityEvent, SystemLog, SystemMetric
from django.contrib.auth import get_user_model
from django.db import models
from django.conf import settings
import json

User = get_user_model()

class SecurityScanner:
    """Security scanner implementation for comprehensive system scans"""
    
    def run_full_scan(self):
        """Run a comprehensive security scan of the system"""
        findings = []
        threat_level = 'low'
        now = timezone.now()
        
        # Check recent high-risk events
        high_risk_events = self._check_high_risk_events(now)
        findings.extend(high_risk_events)
        
        # Check authentication patterns
        auth_findings = self._check_authentication_patterns(now)
        findings.extend(auth_findings)
        
        # Check admin activity
        admin_findings = self._check_admin_activity(now)
        findings.extend(admin_findings)
        
        # Check system metrics
        metric_findings = self._check_system_metrics(now)
        findings.extend(metric_findings)
        
        # Update threat level based on findings
        threat_level = self._calculate_threat_level(findings)
        
        # Log the scan results
        self._log_scan_results(findings, threat_level)
        
        return {
            'findings': findings,
            'threat_level': threat_level,
            'scan_time': now
        }
    
    def _check_high_risk_events(self, now):
        """Check for high-risk security events"""
        findings = []
        
        # Check events in last hour
        hour_ago = now - timezone.timedelta(hours=1)
        high_risk_count = SecurityEvent.objects.filter(
            risk_level='high',
            created_at__gte=hour_ago,
            resolved=False
        ).count()
        
        if high_risk_count > 0:
            findings.append({
                'type': 'unresolved_high_risk',
                'severity': 'high',
                'details': f'Found {high_risk_count} unresolved high-risk events in the last hour'
            })
        
        # Check for unusual event patterns
        event_patterns = SecurityEvent.objects.filter(
            created_at__gte=hour_ago
        ).values('event_type').annotate(
            count=models.Count('id')
        ).order_by('-count')
        
        for pattern in event_patterns:
            if pattern['count'] > 100:  # Threshold for suspicious activity
                findings.append({
                    'type': 'unusual_event_pattern',
                    'severity': 'medium',
                    'details': f'High frequency of {pattern["event_type"]} events: {pattern["count"]} in last hour'
                })
        
        return findings
    
    def _check_authentication_patterns(self, now):
        """Check for suspicious authentication patterns"""
        findings = []
        hour_ago = now - timezone.timedelta(hours=1)
        
        # Check failed login attempts
        failed_logins = SecurityEvent.objects.filter(
            event_type='failed_login',
            created_at__gte=hour_ago
        ).values('source_ip').annotate(
            attempts=models.Count('id')
        ).order_by('-attempts')
        
        for ip in failed_logins:
            if ip['attempts'] > 10:  # Threshold for brute force attempts
                findings.append({
                    'type': 'brute_force_attempt',
                    'severity': 'high',
                    'details': f'Possible brute force from {ip["source_ip"]}: {ip["attempts"]} failed attempts'
                })
        
        # Check successful logins from unusual locations
        suspicious_logins = SecurityEvent.objects.filter(
            event_type='login',
            created_at__gte=hour_ago
        ).exclude(
            source_ip__in=getattr(settings, 'KNOWN_IP_RANGES', [])
        )
        
        if suspicious_logins.exists():
            findings.append({
                'type': 'unusual_login_location',
                'severity': 'medium',
                'details': f'Logins detected from {suspicious_logins.count()} unknown IP addresses'
            })
        
        return findings
    
    def _check_admin_activity(self, now):
        """Check for unusual admin activity"""
        findings = []
        hour_ago = now - timezone.timedelta(hours=1)
        
        # Check admin actions frequency
        admin_actions = SystemLog.objects.filter(
            log_type='admin_action',
            timestamp__gte=hour_ago
        ).values('user').annotate(
            action_count=models.Count('id')
        )
        
        for admin in admin_actions:
            if admin['action_count'] > 50:  # Threshold for suspicious admin activity
                findings.append({
                    'type': 'high_admin_activity',
                    'severity': 'medium',
                    'details': f'High frequency of admin actions: {admin["action_count"]} in last hour'
                })
        
        # Check for critical changes
        critical_changes = SystemLog.objects.filter(
            log_type__in=['settings_change', 'permission_change'],
            timestamp__gte=hour_ago
        )
        
        if critical_changes.exists():
            findings.append({
                'type': 'critical_changes',
                'severity': 'medium',
                'details': f'Detected {critical_changes.count()} critical system changes'
            })
        
        return findings
    
    def _check_system_metrics(self, now):
        """Check system performance and health metrics"""
        findings = []
        hour_ago = now - timezone.timedelta(hours=1)
        
        # Check system metrics
        recent_metrics = SystemMetric.objects.filter(
            timestamp__gte=hour_ago
        ).values('metric_type', 'value')
        
        metrics_map = {}
        for metric in recent_metrics:
            if metric['metric_type'] not in metrics_map:
                metrics_map[metric['metric_type']] = []
            metrics_map[metric['metric_type']].append(metric['value'])
        
        # Analyze each metric type
        for metric_type, values in metrics_map.items():
            avg_value = sum(values) / len(values)
            threshold = getattr(settings, f'METRIC_THRESHOLD_{metric_type.upper()}', None)
            
            if threshold and avg_value > threshold:
                findings.append({
                    'type': f'high_{metric_type}',
                    'severity': 'medium',
                    'details': f'{metric_type} above threshold: {avg_value:.2f} > {threshold}'
                })
        
        return findings
    
    def _calculate_threat_level(self, findings):
        """Calculate overall threat level based on findings"""
        if not findings:
            return 'low'
            
        severity_weights = {
            'high': 3,
            'medium': 2,
            'low': 1
        }
        
        total_weight = sum(severity_weights[f['severity']] for f in findings)
        high_risks = sum(1 for f in findings if f['severity'] == 'high')
        
        if high_risks >= 3 or total_weight >= 10:
            return 'critical'
        elif high_risks >= 1 or total_weight >= 6:
            return 'high'
        elif total_weight >= 3:
            return 'medium'
        return 'low'
    
    def _log_scan_results(self, findings, threat_level):
        """Log the security scan results"""
        SystemLog.objects.create(
            log_type='security_scan',
            action='full_scan',
            details={
                'findings_count': len(findings),
                'threat_level': threat_level,
                'findings': findings
            }
        )