from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response


@api_view(['GET'])
@permission_classes([AllowAny])
def api_root(request):
    """API root endpoint with available endpoints."""
    return Response({
        'message': 'Welcome to AurumX API',
        'version': '1.0.0',
        'endpoints': {
            'investors': {
                'list': '/api/investors/',
                'detail': '/api/investors/{id}/',
                'stats': '/api/investors/stats/',
                'verify': '/api/investors/{id}/verify/',
                'documents': '/api/investors/{id}/documents/'
            },
            'transactions': {
                'list': '/api/transactions/',
                'detail': '/api/transactions/{id}/',
                'stats': '/api/transactions/stats/',
                'status': '/api/transactions/{id}/status/',
                'documents': '/api/transactions/{id}/documents/'
            },
            'portfolios': {
                'list': '/api/portfolios/',
                'detail': '/api/portfolios/{id}/',
                'stats': '/api/portfolios/stats/',
                'allocations': '/api/portfolios/{id}/allocations/',
                'performance': '/api/portfolios/{id}/performance/',
                'valuation': '/api/portfolios/{id}/valuation/'
            },
            'vaults': {
                'list': '/api/portfolios/vaults/',
                'detail': '/api/portfolios/vaults/{id}/'
            },
            'admin': {
                'interface': '/admin/',
                'api_login': '/api/login/',
                'api_logout': '/api/logout/'
            }
        },
        'documentation': {
            'browsable_api': 'Add ?format=json to any endpoint for JSON response',
            'admin_interface': '/admin/ for backend management'
        }
    })



