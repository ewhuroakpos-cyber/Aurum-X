from decimal import Decimal
from django.conf import settings
from pathlib import Path
import os
import json
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional, Tuple
import threading
from django.core.management import call_command
import uuid

logger = logging.getLogger(__name__)

def generate_reference_number():
    """Generate a unique transaction reference number.
    Format: TX-YYYYMMDD-UUID4
    """
    today = datetime.now().strftime('%Y%m%d')
    unique_id = str(uuid.uuid4())[:8]  # First 8 chars of UUID
    return f'TX-{today}-{unique_id}'

# Lock for thread-safe price updates
_price_update_lock = threading.Lock()

def get_price_with_metadata() -> Tuple[Decimal, Optional[dict]]:
    """
    Get current gold price and metadata.
    Returns (price, metadata) tuple. Metadata may be None if not available.
    Automatically refreshes price if it's stale (older than 1 hour).
    """
    price = Decimal('3658.56')  # Current market price as fallback
    metadata = None
    
    try:
        base = Path(settings.BASE_DIR)
        data_dir = base / 'data'
        data_dir.mkdir(exist_ok=True)
        
        # Read price file
        price_file = data_dir / 'gold_price.txt'
        meta_file = data_dir / 'gold_price_meta.json'
        
        needs_refresh = True
        
        if price_file.exists() and meta_file.exists():
            try:
                price = Decimal(price_file.read_text().strip())
                metadata = json.loads(meta_file.read_text())
                
                # Check if price is fresh (less than 1 hour old)
                if 'fetched_at' in metadata:
                    fetch_time = datetime.fromisoformat(metadata['fetched_at'])
                    age = datetime.now(timezone.utc) - fetch_time.replace(tzinfo=timezone.utc)
                    metadata['age_hours'] = age.total_seconds() / 3600
                    needs_refresh = age > timedelta(hours=1)
                    
            except Exception as e:
                logger.warning(f"Failed to read price data: {e}")
                needs_refresh = True
                
        # Refresh price if needed
        if needs_refresh:
            with _price_update_lock:  # Thread-safe update
                try:
                    # Refresh price using management command
                    call_command('update_gold_price', verbosity=0)
                    
                    # Read new price
                    if price_file.exists():
                        price = Decimal(price_file.read_text().strip())
                    if meta_file.exists():
                        metadata = json.loads(meta_file.read_text())
                        
                except Exception as e:
                    logger.error(f"Failed to refresh gold price: {e}")
    
    except Exception as e:
        logger.error(f"Error reading gold price: {e}")
    
    return price, metadata

def get_current_price() -> Decimal:
    """
    Get the current gold price in USD per troy ounce.
    This is the main function that should be used throughout the application.
    Automatically refreshes price if it's stale (older than 1 hour).
    
    Order of resolution:
    1. ENV var GOLD_PRICE_USD (for testing/override)
    2. data/gold_price.txt (updated by management command)
    3. Fallback price
    """
    # Allow override via env for testing
    if 'GOLD_PRICE_USD' in os.environ:
        try:
            return Decimal(os.environ['GOLD_PRICE_USD'])
        except Exception:
            pass
            
    price, _ = get_price_with_metadata()
    return price

    # 4. fallback
    return Decimal('1755.20')
