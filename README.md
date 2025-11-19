# AurumX Backend - Django API

A comprehensive Django backend for the AurumX gold investment platform, providing APIs for investor management, transaction processing, and portfolio tracking.

## Features

### Core Functionality
- **Investor Management**: Complete investor profiles with KYC/AML verification
- **Transaction Processing**: Buy/sell/transfer gold with full audit trail
- **Portfolio Management**: Multi-vault allocation tracking with real-time valuation
- **Vault Management**: Physical gold storage across global locations
- **Admin Interface**: Django admin for backend management

### API Endpoints

#### Investors (`/api/investors/`)
- `GET /` - List all investors with filtering
- `POST /` - Create new investor
- `GET /<id>/` - Get investor details
- `PUT/PATCH /<id>/` - Update investor
- `GET /stats/` - Investor statistics
- `POST /<id>/verify/` - Verify investor documents
- `GET/POST /<id>/documents/` - Manage investor documents

#### Transactions (`/api/transactions/`)
- `GET /` - List all transactions with filtering
- `POST /` - Create new transaction
- `GET /<id>/` - Get transaction details
- `PUT/PATCH /<id>/` - Update transaction
- `GET /stats/` - Transaction statistics
- `POST /<id>/status/` - Update transaction status
- `GET/POST /<id>/documents/` - Manage transaction documents

#### Portfolios (`/api/portfolios/`)
- `GET /` - List all portfolios
- `POST /` - Create new portfolio
- `GET /<id>/` - Get portfolio details
- `PUT/PATCH /<id>/` - Update portfolio
- `GET /stats/` - Portfolio statistics
- `GET/POST /<id>/allocations/` - Manage vault allocations
- `GET/POST /<id>/performance/` - Performance tracking
- `POST /<id>/valuation/` - Update portfolio valuation

#### Vaults (`/api/portfolios/vaults/`)
- `GET /` - List all vaults
- `GET /<id>/` - Get vault details
- `PUT/PATCH /<id>/` - Update vault information

## Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Database Setup
```bash
# Create and apply migrations
python manage.py makemigrations
python manage.py migrate

# Create superuser for admin access
python manage.py createsuperuser
```

### 3. Load Sample Data (Optional)
```bash
# Create sample vaults, investors, and transactions
python manage.py loaddata fixtures/sample_data.json
```

### 4. Run Development Server
```bash
python manage.py runserver
```

- **API Base URL**: http://localhost:8000/api/
- **Admin Interface**: http://localhost:8000/admin/

## Database Models

### Investor
- Personal information and contact details
- Investor type (individual, institutional, family office, sovereign)
- KYC/AML verification status
- Risk tolerance and investment preferences

### Transaction
- Buy/sell/transfer operations
- Pricing and fee tracking
- Vault source/destination
- Status workflow (pending → processing → completed)

### Portfolio
- Total holdings and valuation
- Performance tracking (realized/unrealized gains)
- Multi-vault allocation breakdown

### Vault
- Physical storage locations
- Capacity and utilization tracking
- Storage fees and audit schedules

## Configuration

### Environment Variables
Create a `.env` file:
```env
DEBUG=True
SECRET_KEY=your-secret-key
DATABASE_URL=postgresql://user:password@localhost:5432/aurumx_db
ALLOWED_HOSTS=localhost,127.0.0.1
```

### Production Settings
- Use PostgreSQL database
- Set up Redis for caching
- Configure AWS S3 for file storage
- Enable HTTPS and security headers
- Set up monitoring with Sentry

## API Authentication

Currently configured for development with `AllowAny` permissions. For production:

1. Install JWT authentication:
```bash
pip install djangorestframework-simplejwt
```

2. Update settings:
```python
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
}
```

## Testing

```bash
# Run all tests
python manage.py test

# Run with coverage
coverage run --source='.' manage.py test
coverage report
```

## Deployment

### Docker Deployment
```bash
# Build and run with Docker Compose
docker-compose up --build
```

### Manual Deployment
```bash
# Install production dependencies
pip install -r requirements.txt

# Collect static files
python manage.py collectstatic

# Run with Gunicorn
gunicorn aurumx_backend.wsgi:application
```

## API Documentation

Once running, visit:
- **Swagger UI**: http://localhost:8000/api/docs/
- **ReDoc**: http://localhost:8000/api/redoc/

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

## License

Proprietary - AurumX Gold Investment Platform




