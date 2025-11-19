from django.contrib import admin
from django.utils.html import format_html
from .models import Transaction, TransactionDocument
from django.contrib.admin import StackedInline


class TransactionDocumentInline(StackedInline):
    model = TransactionDocument
    extra = 0
    readonly_fields = ['uploaded_at']
    fields = ['document_type', 'title', 'file', 'uploaded_at']


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    inlines = [TransactionDocumentInline]
    list_display = [
        'investor', 'transaction_type', 'status', 'amount', 
        'price_per_ounce', 'total_value', 'created_at'
    ]
    list_filter = [
        'transaction_type', 'status', 'payment_method', 
        'source_vault', 'destination_vault', 'created_at'
    ]
    search_fields = [
        'investor__name', 'reference_number', 'notes'
    ]
    readonly_fields = ['created_at', 'updated_at', 'total_value']
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('Transaction Information', {
            'fields': (
                'investor', 'transaction_type', 'status', 
                'reference_number'
            )
        }),
        ('Amount & Pricing', {
            'fields': (
                'amount', 'price_per_ounce', 'total_value'
            )
        }),
        ('Fees', {
            'fields': (
                'transaction_fee', 'storage_fee', 'other_fees'
            )
        }),
        ('Vault Information', {
            'fields': ('source_vault', 'destination_vault')
        }),
        ('Payment Information', {
            'fields': ('payment_method',)
        }),
        ('Processing', {
            'fields': ('processed_by', 'completed_at')
        }),
        ('Additional Information', {
            'fields': ('notes', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('investor', 'processed_by')
    
    actions = ['mark_completed', 'mark_failed', 'mark_pending']
    
    def mark_completed(self, request, queryset):
        # Apply each transaction to the investor portfolio when appropriate
        processed = 0
        errors = 0
        for tx in queryset.select_related('investor'):
            try:
                tx.apply_to_portfolio(processed_by=request.user)
                processed += 1
            except Exception:
                errors += 1

        msg = f"Processed {processed} transactions."
        if errors:
            msg += f" {errors} failed to process."
        self.message_user(request, msg)
    mark_completed.short_description = "Mark selected transactions as completed"
    
    def mark_failed(self, request, queryset):
        queryset.update(status='failed')
        self.message_user(request, f"Marked {queryset.count()} transactions as failed.")
    mark_failed.short_description = "Mark selected transactions as failed"
    
    def mark_pending(self, request, queryset):
        queryset.update(status='pending')
        self.message_user(request, f"Marked {queryset.count()} transactions as pending.")
    mark_pending.short_description = "Mark selected transactions as pending"


@admin.register(TransactionDocument)
class TransactionDocumentAdmin(admin.ModelAdmin):
    list_display = [
        'transaction', 'document_type', 'title', 'uploaded_at'
    ]
    list_filter = [
        'document_type', 'uploaded_at'
    ]
    search_fields = [
        'transaction__investor__name', 'title', 'document_type'
    ]
    readonly_fields = ['uploaded_at']
    
    fieldsets = (
        ('Document Information', {
            'fields': ('transaction', 'document_type', 'title', 'file')
        }),
        ('Metadata', {
            'fields': ('uploaded_at',),
            'classes': ('collapse',)
        }),
    )
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('transaction__investor')



