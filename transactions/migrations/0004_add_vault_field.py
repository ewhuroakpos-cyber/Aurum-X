"""Add missing vault FK to TransactionApplication.

This migration is defensive: if the column is already present the migration
will be a no-op at the DB level, but it ensures the schema matches the models
for deployments where earlier steps were missed.
"""
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('transactions', '0003_alter_transactiondocument_options'),
    ]

    operations = [
        # This migration was originally defensive to add a missing `vault` FK
        # to TransactionApplication. The field is already created by
        # `0002_transactionapplication.py` in this repo, so running the
        # AddField here would attempt to create the same column twice and
        # fail on databases (SQLite raises "duplicate column name").
        #
        # Keep this migration present but make it a no-op so test DB creation
        # and fresh deployments don't error. If you later need to perform
        # a schema-altering change, create a new migration instead.
    ]
