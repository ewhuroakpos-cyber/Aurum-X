from rest_framework import generics, status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from .models import Investor, InvestorProfile, InvestorDocument
from .serializers import (
    InvestorSerializer, InvestorCreateSerializer, InvestorUpdateSerializer,
    InvestorDocumentSerializer
)


class InvestorListCreateView(generics.ListCreateAPIView):
    """List all investors or create a new investor."""
    queryset = Investor.objects.all()
    permission_classes = [permissions.AllowAny]  # Change to IsAuthenticated for production
    
    def get_serializer_class(self):
        if self.request.method == 'POST':
            return InvestorCreateSerializer
        return InvestorSerializer
    
    def get_queryset(self):
        queryset = Investor.objects.select_related('user', 'profile').prefetch_related('documents')
        
        # Filtering
        investor_type = self.request.query_params.get('type')
        if investor_type:
            queryset = queryset.filter(investor_type=investor_type)
        
        status_filter = self.request.query_params.get('status')
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        
        country = self.request.query_params.get('country')
        if country:
            queryset = queryset.filter(country__icontains=country)
        
        verified = self.request.query_params.get('verified')
        if verified == 'true':
            queryset = queryset.filter(kyc_verified=True, aml_verified=True)
        
        return queryset.order_by('-created_at')


class InvestorDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Retrieve, update or delete an investor."""
    queryset = Investor.objects.select_related('user', 'profile').prefetch_related('documents')
    permission_classes = [permissions.AllowAny]  # Change to IsAuthenticated for production
    
    def get_serializer_class(self):
        if self.request.method in ['PUT', 'PATCH']:
            return InvestorUpdateSerializer
        return InvestorSerializer


@api_view(['GET'])
@permission_classes([permissions.AllowAny])
def investor_stats(request):
    """Get investor statistics."""
    total_investors = Investor.objects.count()
    active_investors = Investor.objects.filter(status='active').count()
    verified_investors = Investor.objects.filter(kyc_verified=True, aml_verified=True).count()
    
    # Portfolio value statistics
    total_portfolio_value = sum(
        investor.total_portfolio_value for investor in Investor.objects.all()
    )
    
    # Investor type distribution
    type_distribution = {}
    for investor_type, _ in Investor.INVESTOR_TYPES:
        count = Investor.objects.filter(investor_type=investor_type).count()
        type_distribution[investor_type] = count
    
    return Response({
        'total_investors': total_investors,
        'active_investors': active_investors,
        'verified_investors': verified_investors,
        'total_portfolio_value': total_portfolio_value,
        'type_distribution': type_distribution,
        'verification_rate': (verified_investors / total_investors * 100) if total_investors > 0 else 0
    })


@api_view(['POST'])
@permission_classes([permissions.AllowAny])
def verify_investor(request, investor_id):
    """Verify investor documents (KYC, AML, Accreditation)."""
    investor = get_object_or_404(Investor, id=investor_id)
    
    kyc_verified = request.data.get('kyc_verified', investor.kyc_verified)
    aml_verified = request.data.get('aml_verified', investor.aml_verified)
    accreditation_verified = request.data.get('accreditation_verified', investor.accreditation_verified)
    
    investor.kyc_verified = kyc_verified
    investor.aml_verified = aml_verified
    investor.accreditation_verified = accreditation_verified
    investor.save()
    
    serializer = InvestorSerializer(investor)
    return Response(serializer.data)


@api_view(['GET', 'POST'])
@permission_classes([permissions.AllowAny])
def investor_documents(request, investor_id):
    """List or create documents for an investor."""
    investor = get_object_or_404(Investor, id=investor_id)
    
    if request.method == 'GET':
        documents = investor.documents.all()
        serializer = InvestorDocumentSerializer(documents, many=True)
        return Response(serializer.data)
    
    elif request.method == 'POST':
        serializer = InvestorDocumentSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(investor=investor)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)



