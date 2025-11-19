from decimal import Decimal
from django.db import transaction
from transactions.services import get_current_price
from .models import Portfolio, PortfolioAllocation

def update_portfolio_valuations():
    """
    Update all portfolio valuations using current gold price.
    This recalculates market values, unrealized gains/losses, and allocation percentages.
    """
    current_price = Decimal(str(get_current_price()))
    
    with transaction.atomic():
        # Update all portfolios
        portfolios = Portfolio.objects.prefetch_related('allocations').all()
        
        for portfolio in portfolios:
            allocations = list(portfolio.allocations.select_related('vault').all())
            
            # Reset portfolio totals
            portfolio.total_value_usd = Decimal('0')
            portfolio.unrealized_gain_loss = Decimal('0')
            
            # Calculate totals from allocations
            total_cost_basis = Decimal('0')
            total_market_value = Decimal('0')
            total_holdings = Decimal('0')
            
            # Update each allocation
            for allocation in allocations:
                # Calculate values
                market_value = allocation.amount * current_price
                cost_basis = allocation.amount * allocation.average_cost_per_ounce
                
                # Update allocation current value in the DB directly to avoid model save override
                PortfolioAllocation.objects.filter(pk=allocation.pk).update(current_value=market_value)

                # Add to totals
                total_cost_basis += cost_basis
                total_market_value += market_value
                total_holdings += allocation.amount
            
            # Update portfolio totals
            portfolio.total_holdings = total_holdings
            portfolio.total_value_usd = total_market_value
            portfolio.unrealized_gain_loss = total_market_value - total_cost_basis
            
            if total_holdings > 0:
                portfolio.average_cost_per_ounce = total_cost_basis / total_holdings
            else:
                portfolio.average_cost_per_ounce = Decimal('0')
            
            portfolio.save()
            
            # Update allocation percentages in DB directly to avoid save-side effects
            if total_holdings > 0:
                for allocation in allocations:
                    PortfolioAllocation.objects.filter(pk=allocation.pk).update(percentage=(allocation.amount / total_holdings * 100))