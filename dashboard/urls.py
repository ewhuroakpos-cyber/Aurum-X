from django.urls import path
from . import views

app_name = 'dashboard'

urlpatterns = [
    path('', views.investor_dashboard, name='dashboard'),
    path('<int:investor_id>/', views.investor_dashboard, name='investor_dashboard'),
    path('holdings/', views.holdings_view, name='holdings'),
    path('holdings/add/', views.add_holdings_view, name='add_holdings'),
    path('holdings/transfer/', views.transfer_holdings_view, name='transfer_holdings'),
    path('holdings/allocate/', views.allocate_holdings_view, name='allocate_holdings'),
    path("holdings/export/", views.export_holdings, name="export_holdings"),
    path("holdings/export/<str:format>/", views.export_holdings, name="export_holdings_format"),

    # Vault routes
    path('vaults/<int:vault_id>/', views.vault_details, name='vault_details'),
    path('vaults/map/', views.vault_map, name='vault_map'),
    path('vaults/request-inspection/', views.request_inspection, name='request_inspection'),
    path('requests/', views.my_inspection_requests, name='my_inspection_requests'),
    path('vaults/', views.vaults_view, name='vaults'),
    path('audits/', views.audits_view, name='audits'),
    # path('audits/request-audit/', views.request_audit, name='request_audit'),
    path('trading/', views.trading_view, name='trading'),
    path('transactions/', views.transactions_view, name='transactions'),
    path('credit/', views.credit_view, name='credit'),
    path('credit/apply/', views.credit_apply, name='credit_apply'),
    path('credit/history/', views.credit_history, name='credit_history'),
    path('credit/draw/', views.credit_draw, name='credit_draw'),
    path('credit/repay/', views.credit_repay, name='credit_repay'),
    path('credit/limit/', views.credit_limit, name='credit_limit'),
    path('research/', views.research_view, name='research'),
    path('settings/', views.settings_view, name='settings'),
    path('api/<int:investor_id>/data/', views.api_dashboard_data, name='dashboard_data'),
    path('api/gold-price/', views.update_gold_price, name='update_gold_price'),
]

