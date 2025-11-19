from django.core.management.base import BaseCommand
from portfolios.services import update_portfolio_valuations

class Command(BaseCommand):
    help = 'Recalculate and update all portfolio valuations using current price'

    def handle(self, *args, **options):
        self.stdout.write('Updating portfolio valuations...')
        update_portfolio_valuations()
        self.stdout.write('Portfolio valuations updated')
