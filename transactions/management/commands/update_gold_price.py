from django.core.management.base import BaseCommand, CommandError
from decimal import Decimal
import os
import requests
from pathlib import Path
import json
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = 'Fetch latest gold price (USD per ounce) from multiple free APIs and cache to data/gold_price.txt'

    def fetch_from_nbp(self):
        """Get gold price from NBP (National Bank of Poland) API.
        NBP provides gold price in PLN per gram, which we convert to USD per troy ounce.
        """
        try:
            # Get gold price in PLN per gram
            url = 'https://api.nbp.pl/api/cenyzlota/today?format=json'
            headers = {
                'Accept': 'application/json',
                'User-Agent': 'AurumX/1.0 (Gold Price Monitor)'
            }
            self.stdout.write('Requesting gold price from NBP...')
            resp = requests.get(url, headers=headers, timeout=30)
            resp.raise_for_status()
            data = resp.json()
            
            self.stdout.write(f'NBP Response: {data}')
            
            if not data or not isinstance(data, list) or not data[0].get('cena'):
                raise ValueError("Invalid NBP response format")
            
            # Get PLN per gram price
            pln_per_gram = Decimal(str(data[0]['cena']))
            
            # Convert to USD per troy ounce:
            # 1. Convert from grams to troy ounces (1 troy oz = 31.1034768 grams)
            # 2. Convert PLN to USD (current rate ~3.95 PLN per USD)
            GRAMS_PER_TROY_OZ = Decimal('31.1034768')
            PLN_PER_USD = Decimal('3.95')  # Conservative fixed rate
            
            # Calculate: (PLN/gram) * (grams/oz) / (PLN/USD) = USD/oz
            price = float(pln_per_gram * GRAMS_PER_TROY_OZ / PLN_PER_USD)
            
            # Sanity check
            if not (1000 <= price <= 5000):
                raise ValueError(f"Calculated price ${price:.2f} outside expected range")
            
            self.stdout.write(f'Calculated price: ${price:.2f} USD/oz')
            self.stdout.write(f'Based on {pln_per_gram:.2f} PLN/gram')
            
            return price, 'nbp.pl', {
                'data_date': data[0].get('data'),
                'pln_per_gram': float(pln_per_gram),
                'grams_per_troy_oz': float(GRAMS_PER_TROY_OZ),
                'pln_per_usd_rate': float(PLN_PER_USD),
                'calculation': '(PLN/gram) * (31.1034768 grams/oz) / (3.95 PLN/USD) = USD/oz'
            }
        except Exception as e:
            logger.warning(f"NBP API failed: {e}")
            return None, None, None
            
    def fetch_from_exchangerate(self):
        """Try ExchangeRate.host API (free, no key required) as backup"""
        try:
            # Get both XAU/EUR and USD/EUR rates to calculate XAU/USD
            url = 'https://api.exchangerate.host/latest'
            params = {
                'base': 'EUR',
                'symbols': 'USD,XAU',
                'places': 6
            }
            self.stdout.write('Requesting rates from ExchangeRate.host...')
            resp = requests.get(url, params=params, timeout=10)
            resp.raise_for_status()
            data = resp.json()
            
            rates = data.get('rates', {})
            usd_per_eur = Decimal(str(rates.get('USD', 0)))
            xau_per_eur = Decimal(str(rates.get('XAU', 0)))
            
            if not usd_per_eur or not xau_per_eur:
                raise ValueError("Missing required rates")
            
            # Calculate USD per troy ounce
            # If 1 EUR = X USD and 1 EUR = Y XAU
            # Then 1 XAU = X/Y USD
            price = usd_per_eur / xau_per_eur
            
            return float(price), 'exchangerate.host', {
                'timestamp': data.get('timestamp'),
                'rates': rates,
                'calculation': {
                    'USD_per_EUR': float(usd_per_eur),
                    'XAU_per_EUR': float(xau_per_eur)
                }
            }
        except Exception as e:
            logger.warning(f"ExchangeRate.host API failed: {e}")
            return None, None, None

    def fetch_from_metals_api(self):
        """Try Metals-API backup endpoint"""
        try:
            headers = {'x-access-key': os.environ.get('METALS_API_KEY')}
            if not headers['x-access-key']:
                raise ValueError("No API key configured")
                
            url = 'https://api.metals.live/v1/spot/gold'
            self.stdout.write('Requesting from Metals.live API...')
            resp = requests.get(url, headers=headers, timeout=10)
            resp.raise_for_status()
            data = resp.json()
            
            if not data or not isinstance(data, list):
                raise ValueError("Invalid response format")
            
            # Get the latest price
            latest = data[0]
            price = latest.get('price')
            if not price:
                raise ValueError("No price in response")
                
            return float(price), 'metals.live', latest
        except Exception as e:
            logger.warning(f"Metals.live API failed: {e}")
            return None, None, None

    def fetch_from_coingecko(self):
        """Try CoinGecko's gold price endpoint (free, no key required)"""
        try:
            url = 'https://api.coingecko.com/api/v3/simple/price'
            params = {
                'ids': 'gold',
                'vs_currencies': 'usd'
            }
            self.stdout.write('Requesting from CoinGecko API...')
            resp = requests.get(url, params=params, timeout=10)
            resp.raise_for_status()
            data = resp.json()
            
            price = data.get('gold', {}).get('usd')
            if not price:
                raise ValueError("No gold price in response")
                
            return float(price), 'coingecko', data
        except Exception as e:
            logger.warning(f"CoinGecko API failed: {e}")
            return None, None, None

    def handle(self, *args, **options):
        """Try multiple APIs in sequence until we get a valid price."""
        
        # Set up data directory
        base = Path(os.getcwd())
        data_dir = base / 'data'
        data_dir.mkdir(exist_ok=True)
        price_file = data_dir / 'gold_price.txt'
        meta_file = data_dir / 'gold_price_meta.json'

        # Try each API in sequence
        apis = [
            ('NBP.pl', self.fetch_from_nbp),                     # Primary (official central bank data)
            ('ExchangeRate.host', self.fetch_from_exchangerate),  # Secondary (backup)
            ('CoinGecko', self.fetch_from_coingecko),            # Tertiary (backup)
            ('Metals.live', self.fetch_from_metals_api)          # Quaternary (requires key)
        ]

        for api_name, fetch_func in apis:
            self.stdout.write(f'Trying {api_name}...')
            price, source, raw_data = fetch_func()
            
            if price and 1000 <= price <= 5000:  # Sanity check range
                self.stdout.write(f'Successfully got price from {api_name}: ${price:.2f}')
                
                # Write price and metadata
                price_file.write_text(str(price))
                
                meta = {
                    'price_usd': price,
                    'fetched_at': datetime.utcnow().isoformat(),
                    'source': source,
                    'api_name': api_name,
                    'apis_tried': [a[0] for a in apis],
                    'raw_response': raw_data,
                    'sanity_checked': True,
                    'using_fallback': False
                }
                meta_file.write_text(json.dumps(meta, indent=2))
                
                self.stdout.write(self.style.SUCCESS(
                    f'Wrote price {price:.2f} USD/oz to {price_file}\n'
                    f'Metadata written to {meta_file}'
                ))
                return

        # If all APIs failed, log error but use previous price if available
        self.stderr.write('All APIs failed to return a valid price')
        
        try:
            if price_file.exists():
                old_price = Decimal(price_file.read_text().strip())
                old_meta = json.loads(meta_file.read_text()) if meta_file.exists() else {}
                
                # Update metadata but keep price
                meta = {
                    'price_usd': float(old_price),
                    'fetched_at': datetime.utcnow().isoformat(),
                    'source': old_meta.get('source', 'unknown'),
                    'using_previous_price': True,
                    'previous_fetch_time': old_meta.get('fetched_at'),
                    'api_failures': [a[0] for a in apis],
                    'please_check_logs': True
                }
                meta_file.write_text(json.dumps(meta, indent=2))
                
                self.stdout.write(self.style.WARNING(
                    f'Using previous price {old_price} USD/oz - all APIs failed'
                ))
                return
        except Exception as e:
            logger.error(f"Failed to read previous price: {e}")

        # If no previous price, use fallback and raise error
        self.stderr.write('No valid current or previous price available')
        raise CommandError('Failed to fetch gold price from any source')
