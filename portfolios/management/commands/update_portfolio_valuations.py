from django.core.management.base import BaseCommand
from django.utils import timezone
from decimal import Decimal
from pathlib import Path
from portfolios.models import Portfolio
from transactions.services import get_current_price, get_price_with_metadata
import logging

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = 'Update all portfolio valuations with latest gold price'

    def handle(self, *args, **options):
        """
        1. Get latest gold price
        2. Update all portfolio valuations
        3. Create performance records
        """
        try:
            # Get latest price and metadata
            price = float(get_current_price())
            logger.info(f"Got current gold price: {price} USD/oz")

            # Update all portfolios
            portfolios = Portfolio.objects.filter(total_holdings__gt=0)
            updated = 0

            for portfolio in portfolios:
                try:
                    # Calculate new values
                    new_total_value = portfolio.total_holdings * price

                    # Calculate unrealized gain/loss if we have cost basis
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
                    portfolio.portfolioperformance_set.create(
                        date=timezone.now().date(),
                        total_value=new_total_value,
                        total_holdings=portfolio.total_holdings,
                        gold_price=price,
                        daily_return=0,  # Could calculate from previous day
                        cumulative_return=0  # Could calculate from inception
                    )

                    updated += 1
                    
                except Exception as e:
                    logger.error(f"Failed to update portfolio {portfolio.id}: {e}")
                    continue

            self.stdout.write(
                self.style.SUCCESS(
                    f"Updated {updated} portfolios with gold price: {price} USD/oz"
                )
            )

        except Exception as e:
            logger.error(f"Failed to update portfolio valuations: {e}")
            self.stderr.write(f"Error: {e}")