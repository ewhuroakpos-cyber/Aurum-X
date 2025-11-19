from rest_framework import generics, status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from django.utils import timezone
from transactions.services import get_current_price
from .models import Vault, Portfolio, PortfolioAllocation, PortfolioPerformance
from .serializers import (
    VaultSerializer, PortfolioSerializer, PortfolioCreateSerializer, PortfolioUpdateSerializer,
    PortfolioAllocationSerializer, PortfolioPerformanceSerializer
)


class VaultListView(generics.ListAPIView):
    """List all vaults."""
    queryset = Vault.objects.all()
    serializer_class = VaultSerializer
    permission_classes = [permissions.AllowAny]  # Change to IsAuthenticated for production


class VaultDetailView(generics.RetrieveUpdateAPIView):
    """Retrieve or update a vault."""
    queryset = Vault.objects.all()
    serializer_class = VaultSerializer
    permission_classes = [permissions.AllowAny]  # Change to IsAuthenticated for production


class PortfolioListCreateView(generics.ListCreateAPIView):
    """List all portfolios or create a new portfolio."""
    queryset = Portfolio.objects.all()
    permission_classes = [permissions.AllowAny]  # Change to IsAuthenticated for production
    
    def get_serializer_class(self):
        if self.request.method == 'POST':
            return PortfolioCreateSerializer
        return PortfolioSerializer
    
    def get_queryset(self):
        queryset = Portfolio.objects.select_related('investor').prefetch_related('allocations__vault')
        
        # Filtering
        investor_id = self.request.query_params.get('investor')
        if investor_id:
            queryset = queryset.filter(investor_id=investor_id)
        
        min_value = self.request.query_params.get('min_value')
        if min_value:
            queryset = queryset.filter(total_value_usd__gte=min_value)
        
        max_value = self.request.query_params.get('max_value')
        if max_value:
            queryset = queryset.filter(total_value_usd__lte=max_value)
        
        return queryset.order_by('-total_value_usd')


class PortfolioDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Retrieve, update or delete a portfolio."""
    queryset = Portfolio.objects.select_related('investor').prefetch_related('allocations__vault')
    permission_classes = [permissions.AllowAny]  # Change to IsAuthenticated for production
    
    def get_serializer_class(self):
        if self.request.method in ['PUT', 'PATCH']:
            return PortfolioUpdateSerializer
        return PortfolioSerializer


@api_view(['GET'])
@permission_classes([permissions.AllowAny])
def portfolio_stats(request):
    """Get portfolio statistics."""
    from django.db.models import Sum, Count, Avg, Max, Min
    
    # Basic portfolio statistics
    total_portfolios = Portfolio.objects.count()
    total_holdings = Portfolio.objects.aggregate(
        total=Sum('total_holdings')
    )['total'] or 0
    
    total_value = Portfolio.objects.aggregate(
        total=Sum('total_value_usd')
    )['total'] or 0
    
    avg_portfolio_value = Portfolio.objects.aggregate(
        avg=Avg('total_value_usd')
    )['avg'] or 0
    
    # Performance statistics
    total_unrealized_gain_loss = Portfolio.objects.aggregate(
        total=Sum('unrealized_gain_loss')
    )['total'] or 0
    
    total_realized_gain_loss = Portfolio.objects.aggregate(
        total=Sum('realized_gain_loss')
    )['total'] or 0
    
    # Vault allocation statistics
    vault_stats = PortfolioAllocation.objects.values('vault__name', 'vault__vault_type').annotate(
        total_amount=Sum('amount'),
        total_value=Sum('current_value'),
        portfolio_count=Count('portfolio', distinct=True)
    ).order_by('-total_amount')
    
    return Response({
        'total_portfolios': total_portfolios,
        'total_holdings': total_holdings,
        'total_value': total_value,
        'average_portfolio_value': avg_portfolio_value,
        'total_unrealized_gain_loss': total_unrealized_gain_loss,
        'total_realized_gain_loss': total_realized_gain_loss,
        'vault_allocation_stats': list(vault_stats)
    })


@api_view(['GET', 'POST'])
@permission_classes([permissions.AllowAny])
def portfolio_allocations(request, portfolio_id):
    """List or create allocations for a portfolio."""
    portfolio = get_object_or_404(Portfolio, id=portfolio_id)
    
    if request.method == 'GET':
        allocations = portfolio.allocations.select_related('vault')
        serializer = PortfolioAllocationSerializer(allocations, many=True)
        return Response(serializer.data)
    
    elif request.method == 'POST':
        serializer = PortfolioAllocationSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(portfolio=portfolio)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET', 'POST'])
@permission_classes([permissions.AllowAny])
def portfolio_performance(request, portfolio_id):
    """List or create performance records for a portfolio."""
    portfolio = get_object_or_404(Portfolio, id=portfolio_id)
    
    if request.method == 'GET':
        performance = portfolio.performance_history.all()
        serializer = PortfolioPerformanceSerializer(performance, many=True)
        return Response(serializer.data)
    
    elif request.method == 'POST':
        serializer = PortfolioPerformanceSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(portfolio=portfolio)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@permission_classes([permissions.AllowAny])
def update_portfolio_valuation(request, portfolio_id):
    """Update portfolio valuation with current gold price from price service."""
    portfolio = get_object_or_404(Portfolio, id=portfolio_id)
    
    # Get price from service (ignore optional metadata)
    price = float(get_current_price())
    
    # Calculate new total value
    new_total_value = portfolio.total_holdings * price
    
    # Calculate unrealized gain/loss
    if portfolio.average_cost_per_ounce > 0:
        cost_basis = portfolio.total_holdings * portfolio.average_cost_per_ounce
        unrealized_gain_loss = new_total_value - cost_basis
    else:
        unrealized_gain_loss = 0
    
    # Update portfolio
    portfolio.total_value_usd = new_total_value
    portfolio.unrealized_gain_loss = unrealized_gain_loss
    portfolio.last_valuation = timezone.now()
    portfolio.save()
    
    # Create performance record
    PortfolioPerformance.objects.create(
        portfolio=portfolio,
        date=timezone.now().date(),
        total_value=new_total_value,
        total_holdings=portfolio.total_holdings,
        gold_price=price,
        daily_return=0,  # Calculate based on previous day
        cumulative_return=0  # Calculate based on cost basis
    )
    
    serializer = PortfolioSerializer(portfolio)
    return Response(serializer.data)




