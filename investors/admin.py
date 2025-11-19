from django.contrib import admin
from django.utils.html import format_html
from .models import Investor, InvestorProfile, InvestorDocument
from dashboard.models import InspectionRequest


class InspectionRequestInline(admin.TabularInline):
    model = InspectionRequest
    fields = ('vault', 'contact_email', 'preferred_date', 'status', 'created_at')
    readonly_fields = ('created_at',)
    extra = 0



@admin.register(Investor)
class InvestorAdmin(admin.ModelAdmin):
    list_display = [
        'name', 'email', 'investor_type', 'status', 
        'total_portfolio_value', 'kyc_verified', 'aml_verified', 
        'created_at'
    ]
    list_filter = [
        'investor_type', 'status', 'kyc_verified', 'aml_verified', 
        'accreditation_verified', 'country', 'risk_tolerance', 'created_at'
    ]
    search_fields = ['name', 'email', 'phone', 'country']
    readonly_fields = ['created_at', 'updated_at', 'last_login']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'email', 'phone', 'user')
        }),
        ('Investor Details', {
            'fields': ('investor_type', 'status', 'country', 'risk_tolerance')
        }),
        ('Financial Information', {
            'fields': ('total_portfolio_value',)
        }),
        ('Compliance & Verification', {
            'fields': ('kyc_verified', 'aml_verified', 'accreditation_verified')
        }),
        ('Metadata', {
            'fields': ('created_at', 'updated_at', 'last_login'),
            'classes': ('collapse',)
        }),
    )
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('user')

    inlines = [InspectionRequestInline]
    
    actions = ['verify_kyc', 'verify_aml', 'verify_accreditation']
    
    def verify_kyc(self, request, queryset):
        queryset.update(kyc_verified=True)
        self.message_user(request, f"KYC verified for {queryset.count()} investors.")
    verify_kyc.short_description = "Verify KYC for selected investors"
    
    def verify_aml(self, request, queryset):
        queryset.update(aml_verified=True)
        self.message_user(request, f"AML verified for {queryset.count()} investors.")
    verify_aml.short_description = "Verify AML for selected investors"
    
    def verify_accreditation(self, request, queryset):
        queryset.update(accreditation_verified=True)
        self.message_user(request, f"Accreditation verified for {queryset.count()} investors.")
    verify_accreditation.short_description = "Verify accreditation for selected investors"


@admin.register(InvestorProfile)
class InvestorProfileAdmin(admin.ModelAdmin):
    list_display = [
        'investor', 'company', 'job_title', 'industry', 
        'preferred_contact_method', 'newsletter_subscription'
    ]
    list_filter = [
        'industry', 'preferred_contact_method', 'newsletter_subscription', 
        'created_at'
    ]
    search_fields = [
        'investor__name', 'investor__email', 'company', 'job_title'
    ]
    readonly_fields = ['created_at', 'updated_at']
    
    fieldsets = (
        ('Professional Information', {
            'fields': ('investor', 'company', 'job_title', 'industry')
        }),
        ('Investment Preferences', {
            'fields': (
                'investment_goals', 'preferred_vault_locations', 
                'minimum_investment', 'maximum_investment'
            )
        }),
        ('Contact Preferences', {
            'fields': ('preferred_contact_method', 'newsletter_subscription')
        }),
        ('Additional Information', {
            'fields': ('notes', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('investor')


@admin.register(InvestorDocument)
class InvestorDocumentAdmin(admin.ModelAdmin):
    list_display = [
        'investor', 'document_type', 'title', 'is_verified', 
        'verified_by', 'uploaded_at'
    ]
    list_filter = [
        'document_type', 'is_verified', 'verified_by', 'uploaded_at'
    ]
    search_fields = [
        'investor__name', 'title', 'document_type'
    ]
    readonly_fields = ['uploaded_at']
    
    fieldsets = (
        ('Document Information', {
            'fields': ('investor', 'document_type', 'title', 'file')
        }),
        ('Verification', {
            'fields': ('is_verified', 'verified_by', 'verified_at')
        }),
        ('Metadata', {
            'fields': ('uploaded_at',),
            'classes': ('collapse',)
        }),
    )
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('investor', 'verified_by')
    
    actions = ['verify_documents', 'unverify_documents']
    
    def verify_documents(self, request, queryset):
        queryset.update(is_verified=True, verified_by=request.user)
        self.message_user(request, f"Verified {queryset.count()} documents.")
    verify_documents.short_description = "Verify selected documents"
    
    def unverify_documents(self, request, queryset):
        queryset.update(is_verified=False, verified_by=None, verified_at=None)
        self.message_user(request, f"Unverified {queryset.count()} documents.")
    unverify_documents.short_description = "Unverify selected documents"


