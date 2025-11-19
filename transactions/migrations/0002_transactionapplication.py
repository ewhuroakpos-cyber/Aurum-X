# Generated migration: create TransactionApplication model
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):

    dependencies = [
        ('transactions', '0001_initial'),
    ]

    operations = [
        migrations.CreateModel(
            name='TransactionApplication',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('applied_at', models.DateTimeField(auto_now_add=True)),
                ('processed_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to='auth.user')),
                ('transaction', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='application', to='transactions.transaction')),
                ('vault', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='transaction_applications', to='portfolios.vault')),
            ],
            options={
                'verbose_name': 'Transaction Application',
                'verbose_name_plural': 'Transaction Applications',
            },
        ),
    ]
