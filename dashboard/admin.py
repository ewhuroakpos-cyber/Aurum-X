from django.contrib import admin
from .models import InspectionRequest


@admin.register(InspectionRequest)
class InspectionRequestAdmin(admin.ModelAdmin):
    list_display = ('vault', 'investor', 'contact_email', 'status', 'preferred_date', 'created_at')
    list_filter = ('status', 'vault')
    search_fields = ('contact_email', 'notes', 'investor__name')
    readonly_fields = ('created_at', 'updated_at')
