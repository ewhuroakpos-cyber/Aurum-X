from django.urls import path
from . import views

urlpatterns = [
    path('', views.InvestorListCreateView.as_view(), name='investor-list-create'),
    path('<int:pk>/', views.InvestorDetailView.as_view(), name='investor-detail'),
    path('stats/', views.investor_stats, name='investor-stats'),
    path('<int:investor_id>/verify/', views.verify_investor, name='investor-verify'),
    path('<int:investor_id>/documents/', views.investor_documents, name='investor-documents'),
]



