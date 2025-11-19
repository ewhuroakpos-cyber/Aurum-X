from django.urls import path
from . import views, api_views, vault_api

app_name = 'admin_dashboard'

urlpatterns = [
    # Main dashboard views
    path('', views.admin_dashboard, name='dashboard'),
    path('users/', views.users_management, name='users'),
    path('users/<int:user_id>/', views.user_detail, name='user_detail'),
    path('users/<int:user_id>/credit/', views.user_credit, name='user_credit'),
    
    path('holdings/', views.holdings_management, name='holdings'),
    path('holdings/<int:investor_id>/<int:vault_id>/adjust/', views.holdings_adjust, name='holdings_adjust'),
    path('holdings/<int:investor_id>/<int:vault_id>/transfer/', views.holdings_transfer, name='holdings_transfer'),
    
    path('transactions/', views.transactions_monitoring, name='transactions'),
    path('transactions/<int:transaction_id>/', views.transaction_detail, name='transaction_detail'),
    
    path('vaults/', views.vaults_management, name='vaults'),
    path('vaults/new/', views.vault_create, name='vault_create'),
    path('vaults/<int:vault_id>/manage/', views.vault_manage, name='vault_manage'),
    
    path('security/', views.security_center, name='security'),
    path('security/scan-results/', views.security_scan_results, name='security_scan_results'),
    path('security/event/<int:event_id>/', views.security_event_detail, name='security_event_detail'),
    path('security/ip-blocks/', views.ip_blocks, name='ip_blocks'),
    path('security/ip-blocks/add/', views.add_ip_block, name='add_ip_block'),
    path('security/ip-blocks/<int:block_id>/remove/', views.remove_ip_block, name='remove_ip_block'),
    path('security/events/<int:event_id>/resolve/', views.resolve_security_event, name='resolve_security_event'),
    
    path('approvals/', views.approvals_queue, name='approvals'),
    path('approvals/<int:approval_id>/', views.approval_detail, name='approval_detail'),
    path('approvals/bulk/', views.approvals_bulk_action, name='approvals_bulk_action'),
    
    path('inspection-requests/', views.inspection_requests_management, name='inspection_requests'),
    path('inspection-requests/<int:request_id>/', views.inspection_request_detail, name='inspection_request_detail'),
    path('inspection-requests/action/', views.inspection_request_action, name='inspection_request_action'),
    
    path('analytics/', views.analytics_reports, name='analytics'),
    path('settings/', views.system_settings, name='settings'),
    
    # API endpoints - Core functionality
    path('api/dashboard-stats/', views.api_dashboard_stats, name='api_dashboard_stats'),
    path('api/user-action/', views.api_user_action, name='api_user_action'),
    path('api/transaction-action/', views.api_transaction_action, name='api_transaction_action'),
        path('api/transaction/<int:transaction_id>/', views.api_transaction_details, name='api_transaction_details'),
    path('api/refresh-gold-price/', views.api_refresh_gold_price, name='api_refresh_gold_price'),
    path('api/vault-update/', views.api_vault_update, name='api_vault_update'),
    path('api/vault/action/', vault_api.vault_action, name='vault_action'),
    path('api/vault/settings/', vault_api.update_vault_settings, name='update_vault_settings'),
    path('api/vault/security-scan/', vault_api.run_vault_security_scan, name='run_vault_security_scan'),
    path('api/portfolio-adjust/', views.api_portfolio_adjust, name='api_portfolio_adjust'),
    path('api/transfer-between-vaults/', views.api_transfer_between_vaults, name='api_transfer_between_vaults'),
    path('api/credit-update/', views.api_credit_update, name='api_credit_update'),
    path('api/approval-action/', views.api_approval_action, name='api_approval_action'),
    path('api/email-test/', views.api_email_test, name='api_email_test'),
    
    # API endpoints - Security
    path('api/security/scan/', api_views.run_security_scan, name='run_security_scan'),
    path('api/security/event/<int:event_id>/resolve/', api_views.resolve_security_event, name='resolve_security_event'),
    path('api/security/block-ip/', api_views.block_ip, name='block_ip'),
    path('api/security/emergency-lockdown/', api_views.emergency_lockdown, name='emergency_lockdown'),
    path('api/security/force-logout/', api_views.force_logout, name='force_logout'),
]





