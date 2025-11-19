from django.utils.deprecation import MiddlewareMixin
from transactions.services import get_price_with_metadata
import logging

logger = logging.getLogger(__name__)

class GoldPriceMiddleware(MiddlewareMixin):
    """Middleware to ensure gold price is fresh for every request."""
    
    def process_request(self, request):
        """Check and refresh gold price if needed."""
        try:
            # Just calling this will refresh if needed
            get_price_with_metadata()
        except Exception as e:
            logger.error(f"Error refreshing gold price in middleware: {e}")
        return None  # Continue processing request