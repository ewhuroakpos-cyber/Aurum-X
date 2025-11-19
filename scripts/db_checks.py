import os
import sys
import django
from pprint import pprint

# Ensure project root is on sys.path so Django settings can be imported
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'aurumx_backend.settings')
django.setup()

from django.db import connection
from django.conf import settings

print('DATABASES:')
pprint(settings.DATABASES['default'])

print('\nPRAGMA table_info for transactions_transactionapplication:')
cur = connection.cursor()
cur.execute("PRAGMA table_info('transactions_transactionapplication')")
rows = cur.fetchall()
pprint(rows)

print('\nSample row count (transactions_transactionapplication):')
cur.execute('SELECT COUNT(*) FROM transactions_transactionapplication')
print(cur.fetchone()[0])
