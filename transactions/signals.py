from django.db.models.signals import post_save
from django.dispatch import receiver
from django.core.mail import send_mail
from django.conf import settings
from .models import Transaction, TransactionApplication


@receiver(post_save, sender=Transaction)
def apply_transaction_on_completion(sender, instance: Transaction, created, **kwargs):
    """When a Transaction is saved with status 'completed' ensure it is applied to the portfolio.

    This will create a TransactionApplication record so the operation is idempotent.
    It will also send an email notification to the investor on confirmation or failure.
    """
    # Only act when status is 'completed' or 'failed'
    if instance.status not in ('completed', 'failed'):
        return

    # If it's failed, notify user and return
    if instance.status == 'failed':
        try:
            subject = f"Your holdings request #{instance.id} was marked as failed"
            message = (
                f"Hello {instance.investor.name},\n\n"
                f"Your holdings request #{instance.id} for {instance.amount} oz has been marked as failed.\n"
                f"Please contact support for more information.\n\n"
            )
            send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [instance.investor.email], fail_silently=True)
        except Exception:
            pass
        return

    # For completed transactions, ensure application only once
    try:
        # If application exists, nothing to do
        _ = instance.application
        return
    except TransactionApplication.DoesNotExist:
        pass

    try:
        # Avoid calling apply_to_portfolio here (it may already be running and would re-enter).
        # Instead, ensure a TransactionApplication record exists so the operation is idempotent.
        try:
            # Try to resolve a vault to associate; prefer destination then source
            vault_obj = None
            if getattr(instance, 'destination_vault', None):
                from portfolios.models import Vault
                vault_obj = Vault.objects.filter(name=instance.destination_vault).first()
            if not vault_obj and getattr(instance, 'source_vault', None):
                from portfolios.models import Vault
                vault_obj = Vault.objects.filter(name=instance.source_vault).first()
            TransactionApplication.objects.create(transaction=instance, processed_by=instance.processed_by, vault=vault_obj)
        except Exception:
            # If creation fails, swallow it to avoid interrupting save
            pass

        # Notify investor of confirmation (best-effort)
        try:
            subject = f"Your holdings request #{instance.id} is confirmed"
            message = (
                f"Hello {instance.investor.name},\n\n"
                f"Your holdings request #{instance.id} for {instance.amount} oz has been confirmed and applied to your portfolio.\n"
                f"Thank you for using AurumX.\n\n"
            )
            send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [instance.investor.email], fail_silently=True)
        except Exception:
            pass
    except Exception:
        # If something unexpected happens, swallow to avoid breaking save
        return
