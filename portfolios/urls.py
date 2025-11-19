from django.urls import path
from . import views

urlpatterns = [
    path('vaults/', views.VaultListView.as_view(), name='vault-list'),
    path('vaults/<int:pk>/', views.VaultDetailView.as_view(), name='vault-detail'),
    path('', views.PortfolioListCreateView.as_view(), name='portfolio-list-create'),
    path('<int:pk>/', views.PortfolioDetailView.as_view(), name='portfolio-detail'),
    path('stats/', views.portfolio_stats, name='portfolio-stats'),
    path('<int:portfolio_id>/allocations/', views.portfolio_allocations, name='portfolio-allocations'),
    path('<int:portfolio_id>/performance/', views.portfolio_performance, name='portfolio-performance'),
    path('<int:portfolio_id>/valuation/', views.update_portfolio_valuation, name='portfolio-valuation'),
]




