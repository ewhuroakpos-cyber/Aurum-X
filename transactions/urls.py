from django.urls import path
from . import views

urlpatterns = [
    path('', views.TransactionListCreateView.as_view(), name='transaction-list-create'),
    path('<int:pk>/', views.TransactionDetailView.as_view(), name='transaction-detail'),
    path('stats/', views.transaction_stats, name='transaction-stats'),
    path('<int:transaction_id>/status/', views.update_transaction_status, name='transaction-status'),
    path('<int:transaction_id>/documents/', views.transaction_documents, name='transaction-documents'),
]




