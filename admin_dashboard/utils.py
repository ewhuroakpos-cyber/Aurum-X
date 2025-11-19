import csv
from django.http import HttpResponse
from datetime import datetime

def export_transactions_csv(transactions):
    """Generate CSV file from transactions"""
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="transactions_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv"'
    
    writer = csv.writer(response)
    writer.writerow([
        'Transaction ID', 
        'Type',
        'User Email',
        'Amount (oz)',
        'Value (USD)',
        'Status',
        'Risk Level',
        'Created At'
    ])

    for tx in transactions:
        writer.writerow([
            tx.id,
            tx.get_transaction_type_display(),
            tx.investor.email if tx.investor else 'N/A',
            tx.amount,
            tx.total_value,
            tx.status,
            tx.risk_level,
            tx.created_at.strftime('%Y-%m-%d %H:%M:%S')
        ])
    
    return response