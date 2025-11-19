from rest_framework import generics, status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from django.utils import timezone
from .models import Transaction, TransactionDocument
from .serializers import (
    TransactionSerializer, TransactionCreateSerializer, TransactionUpdateSerializer,
    TransactionDocumentSerializer
)


class TransactionListCreateView(generics.ListCreateAPIView):
    """List all transactions or create a new transaction."""
    queryset = Transaction.objects.all()
    permission_classes = [permissions.AllowAny]  # Change to IsAuthenticated for production
    
    def get_serializer_class(self):
        if self.request.method == 'POST':
            return TransactionCreateSerializer
        return TransactionSerializer
    
    def get_queryset(self):
        queryset = Transaction.objects.select_related('investor', 'processed_by').prefetch_related('documents')
        
        # Filtering
        transaction_type = self.request.query_params.get('type')
        if transaction_type:
            queryset = queryset.filter(transaction_type=transaction_type)
        
        status_filter = self.request.query_params.get('status')
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        
        investor_id = self.request.query_params.get('investor')
        if investor_id:
            queryset = queryset.filter(investor_id=investor_id)
        
        vault = self.request.query_params.get('vault')
        if vault:
            queryset = queryset.filter(
                models.Q(source_vault=vault) | models.Q(destination_vault=vault)
            )
        
        date_from = self.request.query_params.get('date_from')
        if date_from:
            queryset = queryset.filter(created_at__date__gte=date_from)
        
        date_to = self.request.query_params.get('date_to')
        if date_to:
            queryset = queryset.filter(created_at__date__lte=date_to)
        
        return queryset.order_by('-created_at')


class TransactionDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Retrieve, update or delete a transaction."""
    queryset = Transaction.objects.select_related('investor', 'processed_by').prefetch_related('documents')
    permission_classes = [permissions.AllowAny]  # Change to IsAuthenticated for production
    
    def get_serializer_class(self):
        if self.request.method in ['PUT', 'PATCH']:
            return TransactionUpdateSerializer
        return TransactionSerializer


@api_view(['GET'])
@permission_classes([permissions.AllowAny])
def transaction_stats(request):
    """Get transaction statistics."""
    from django.db.models import Sum, Count, Avg
    from django.db import models
    
    # Basic counts
    total_transactions = Transaction.objects.count()
    pending_transactions = Transaction.objects.filter(status='pending').count()
    completed_transactions = Transaction.objects.filter(status='completed').count()
    
    # Financial statistics
    total_volume = Transaction.objects.filter(status='completed').aggregate(
        total=Sum('total_value')
    )['total'] or 0
    
    total_fees = Transaction.objects.filter(status='completed').aggregate(
        total=Sum(models.F('transaction_fee') + models.F('storage_fee') + models.F('other_fees'))
    )['total'] or 0
    
    avg_transaction_value = Transaction.objects.filter(status='completed').aggregate(
        avg=Avg('total_value')
    )['avg'] or 0
    
    # Transaction type distribution
    type_stats = Transaction.objects.values('transaction_type').annotate(
        count=Count('id'),
        total_value=Sum('total_value')
    ).order_by('-count')
    
    # Status distribution
    status_stats = Transaction.objects.values('status').annotate(
        count=Count('id')
    ).order_by('-count')
    
    return Response({
        'total_transactions': total_transactions,
        'pending_transactions': pending_transactions,
        'completed_transactions': completed_transactions,
        'total_volume': total_volume,
        'total_fees': total_fees,
        'average_transaction_value': avg_transaction_value,
        'transaction_type_distribution': list(type_stats),
        'status_distribution': list(status_stats)
    })


@api_view(['POST'])
@permission_classes([permissions.AllowAny])
def update_transaction_status(request, transaction_id):
    """Update transaction status."""
    transaction = get_object_or_404(Transaction, id=transaction_id)
    
    new_status = request.data.get('status')
    if new_status not in [choice[0] for choice in Transaction.STATUS_CHOICES]:
        return Response(
            {'error': 'Invalid status'}, 
            status=status.HTTP_400_BAD_REQUEST
        )
    
    transaction.status = new_status
    
    # Set completion timestamp if marking as completed
    if new_status == 'completed':
        transaction.completed_at = timezone.now()
    
    transaction.save()
    
    serializer = TransactionSerializer(transaction)
    return Response(serializer.data)


@api_view(['GET', 'POST'])
@permission_classes([permissions.AllowAny])
def transaction_documents(request, transaction_id):
    """List or create documents for a transaction."""
    transaction = get_object_or_404(Transaction, id=transaction_id)
    
    if request.method == 'GET':
        documents = transaction.documents.all()
        serializer = TransactionDocumentSerializer(documents, many=True)
        return Response(serializer.data)
    
    elif request.method == 'POST':
        serializer = TransactionDocumentSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(transaction=transaction)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)



