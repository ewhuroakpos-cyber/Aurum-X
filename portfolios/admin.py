from django.contrib import admin
from django.utils.html import format_html
from .models import Vault, Portfolio, PortfolioAllocation, PortfolioPerformance
from dashboard.models import InspectionRequest


class InspectionRequestInline(admin.TabularInline):
    model = InspectionRequest
    fields = ('investor', 'contact_email', 'preferred_date', 'status', 'created_at')
    readonly_fields = ('created_at',)
    extra = 0


@admin.register(Vault)
class VaultAdmin(admin.ModelAdmin):
    list_display = [
        'name', 'vault_type', 'location', 'current_holdings', 
        'total_capacity', 'utilization_percentage_display', 'is_active'
    ]
    list_filter = [
        'vault_type', 'country', 'is_active', 'insurance_covered', 
        'audit_frequency', 'created_at'
    ]
    search_fields = ['name', 'location', 'country']
    readonly_fields = [
        'created_at', 'updated_at', 'current_holdings', 
        'available_capacity', 'utilization_percentage'
    ]
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'vault_type', 'location', 'country')
        }),
        ('Capacity', {
            'fields': (
                'total_capacity', 'current_holdings', 
                'available_capacity', 'utilization_percentage'
            )
        }),
        ('Storage Fees', {
            'fields': ('monthly_storage_fee_per_ounce',)
        }),
        ('Security & Compliance', {
            'fields': (
                'insurance_covered', 'audit_frequency', 'last_audit'
            )
        }),
        ('Status', {
            'fields': ('is_active',)
        }),
        ('Metadata', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def utilization_percentage_display(self, obj):
        percentage_value = float(obj.utilization_percentage)
        color = 'red' if percentage_value > 90 else 'orange' if percentage_value > 75 else 'green'
        percentage_text = f"{percentage_value:.1f}%"
        return format_html(
            '<span style="color: {};">{}</span>',
            color, percentage_text
        )
    utilization_percentage_display.short_description = 'Utilization %'

    inlines = [InspectionRequestInline]


@admin.register(Portfolio)
class PortfolioAdmin(admin.ModelAdmin):
    list_display = [
        'investor', 'total_holdings', 'total_value_usd', 
        'average_cost_per_ounce', 'total_return_percentage_display', 
        'last_valuation'
    ]
    list_filter = [
        'investor__investor_type', 'investor__status', 
        'last_valuation', 'created_at'
    ]
    search_fields = [
        'investor__name', 'investor__email'
    ]
    readonly_fields = [
        'created_at', 'updated_at', 'total_return_percentage'
    ]
    
    fieldsets = (
        ('Investor', {
            'fields': ('investor',)
        }),
        ('Portfolio Summary', {
            'fields': (
                'total_holdings', 'total_value_usd', 
                'average_cost_per_ounce'
            )
        }),
        ('Performance Metrics', {
            'fields': (
                'unrealized_gain_loss', 'realized_gain_loss', 
                'total_return_percentage'
            )
        }),
        ('Valuation', {
            'fields': ('last_valuation',)
        }),
        ('Metadata', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('investor')
    
    def total_return_percentage_display(self, obj):
        percentage_value = float(obj.total_return_percentage)
        color = 'green' if percentage_value >= 0 else 'red'
        sign = '+' if percentage_value >= 0 else ''
        percentage_text = f"{sign}{percentage_value:.2f}%"
        return format_html(
            '<span style="color: {};">{}</span>',
            color, percentage_text
        )
    total_return_percentage_display.short_description = 'Total Return %'


@admin.register(PortfolioAllocation)
class PortfolioAllocationAdmin(admin.ModelAdmin):
    list_display = [
        'portfolio', 'vault', 'amount', 'percentage', 
        'average_cost_per_ounce', 'current_value', 'is_active'
    ]
    list_filter = [
        'vault__vault_type', 'vault__country', 'is_active', 
        'allocated_at'
    ]
    search_fields = [
        'portfolio__investor__name', 'vault__name'
    ]
    readonly_fields = ['allocated_at', 'updated_at', 'current_value']
    
    fieldsets = (
        ('Allocation Information', {
            'fields': ('portfolio', 'vault', 'amount', 'percentage')
        }),
        ('Cost Information', {
            'fields': ('average_cost_per_ounce', 'current_value')
        }),
        ('Status', {
            'fields': ('is_active',)
        }),
        ('Metadata', {
            'fields': ('allocated_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('portfolio__investor', 'vault')


@admin.register(PortfolioPerformance)
class PortfolioPerformanceAdmin(admin.ModelAdmin):
    list_display = [
        'portfolio', 'date', 'total_value', 'total_holdings', 
        'gold_price', 'daily_return', 'cumulative_return'
    ]
    list_filter = [
        'date', 'portfolio__investor__investor_type'
    ]
    search_fields = [
        'portfolio__investor__name'
    ]
    readonly_fields = ['created_at']
    date_hierarchy = 'date'
    
    fieldsets = (
        ('Performance Information', {
            'fields': ('portfolio', 'date')
        }),
        ('Portfolio Metrics', {
            'fields': (
                'total_value', 'total_holdings', 'gold_price'
            )
        }),
        ('Returns', {
            'fields': ('daily_return', 'cumulative_return')
        }),
        ('Metadata', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('portfolio__investor')



