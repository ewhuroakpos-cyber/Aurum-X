from django.http import HttpResponse, JsonResponse
from django.db.models import Sum, Count, Q
from django.utils import timezone
import json
import csv
from datetime import datetime, timedelta

from transactions.models import Transaction
from .models import SystemLog

def export_transactions_csv(transactions):
    """Helper function to export transactions to CSV"""
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="transactions_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv"'
    
    writer = csv.writer(response)
    writer.writerow(['ID', 'Type', 'User', 'Amount (oz)', 'Value (USD)', 'Status', 'Created At'])
    
    for tx in transactions:
        writer.writerow([
            tx.id,
            tx.get_transaction_type_display(),
            tx.investor.email if tx.investor else 'N/A',
            tx.amount,
            tx.total_value,
            tx.status,
            tx.created_at.strftime('%Y-%m-%d %H:%M:%S')
        ])
    
    return response

def get_transaction_risk_level(transaction):
    """Calculate risk level for a transaction"""
    # Check for high-risk indicators
    risk_factors = 0
    
    # Factor 1: Large transaction
    if transaction.amount > 1000:
        risk_factors += 2
    elif transaction.amount > 500:
        risk_factors += 1
        
    # Factor 2: Recent activity
    recent_tx_count = Transaction.objects.filter(
        investor=transaction.investor,
        created_at__gte=timezone.now() - timedelta(hours=24)
    ).count()
    
    if recent_tx_count > 5:
        risk_factors += 2
    elif recent_tx_count > 2:
        risk_factors += 1
        
    # Factor 3: New user (less than 30 days)
    if transaction.investor.date_joined > timezone.now() - timedelta(days=30):
        risk_factors += 1
        
    if risk_factors >= 3:
        return 'high'
    elif risk_factors >= 1:
        return 'medium'
    return 'low'