from django.contrib.admin.views.decorators import staff_member_required
from django.http import JsonResponse
from django.utils import timezone
from transactions.models import Transaction


@staff_member_required
def api_transaction_details(request, transaction_id):
    """Get detailed transaction information for the modal view."""
    try:
        tx = Transaction.objects.select_related('investor').get(id=transaction_id)
        from .transaction_utils import get_transaction_risk_level

        return JsonResponse({
            'id': tx.id,
            'type': tx.get_transaction_type_display(),
            'amount': f"{tx.amount} oz (${tx.total_value:,.2f})",
            'status': tx.status,
            'risk_level': get_transaction_risk_level(tx),
            'created_at': tx.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            'investor': {
                'name': tx.investor.name if tx.investor else 'N/A',
                'email': tx.investor.email if tx.investor else 'N/A',
            }
        })
    except Transaction.DoesNotExist:
        return JsonResponse({'error': 'Transaction not found'}, status=404)