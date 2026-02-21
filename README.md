# Modish Mix Store - Backend API

A high-performance, scalable e-commerce backend API built with FastAPI for the Kenyan market.

## 🚀 Features

- **FastAPI Framework**: Modern, fast web framework for building APIs
- **Async Database**: PostgreSQL with SQLAlchemy async ORM
- **Redis Integration**: Caching, sessions, and background tasks
- **M-Pesa Integration**: Local mobile money payment processing
- **Multi-currency Support**: KES (primary) with international currency support
- **Localization**: English (primary) with Swahili fallback
- **KRA Compliance**: VAT integration and tax reporting
- **Security**: JWT authentication, rate limiting, and CORS
- **Monitoring**: Health checks, logging, and metrics

## 🏗️ Architecture

```
backend/
├── app/
│   ├── api/            # API endpoints and routers
│   ├── core/           # Configuration, logging, security
│   ├── crud/           # Database CRUD operations
│   ├── db/             # Database configuration and models
│   ├── models/         # SQLAlchemy models
│   ├── schemas/        # Pydantic schemas
│   ├── services/       # Business logic services
│   └── utils/          # Utility functions
├── tests/              # Test suite
├── docs/               # API documentation
├── requirements.txt    # Python dependencies
└── README.md          # This file
```

## 🛠️ Tech Stack

- **Framework**: FastAPI 0.104+
- **Database**: PostgreSQL 14+ with asyncpg
- **ORM**: SQLAlchemy 2.0+ (async)
- **Cache**: Redis 6+
- **Authentication**: JWT with OAuth2
- **Payments**: M-Pesa, Stripe
- **Notifications**: SMS, WhatsApp, USSD
- **Deployment**: Docker + Kubernetes

## 📋 Prerequisites

- Python 3.12+
- PostgreSQL 14+
- Redis 6+
- Docker (optional)

## 🚀 Quick Start

### 1. Clone and Setup

```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Environment Configuration

Create a `.env` file in the backend directory:

```env
# Application
ENVIRONMENT=development
DEBUG=true
SECRET_KEY=your-secret-key-here

# Database
DATABASE_URL=postgresql+asyncpg://postgres:password@localhost:5432/modish_mix

# Redis
REDIS_URL=redis://localhost:6379/0

# M-Pesa (Sandbox)
MPESA_CONSUMER_KEY=your-mpesa-consumer-key
MPESA_CONSUMER_SECRET=your-mpesa-consumer-secret
MPESA_PASSKEY=your-mpesa-passkey
MPESA_SHORTCODE=your-mpesa-shortcode
MPESA_CALLBACK_URL=https://modish.a3slabs.co.ke/api/v1/payments/mpesa/callback
BACKEND_BASE_URL=https://modish.a3slabs.co.ke

# Stripe
STRIPE_SECRET_KEY=your-stripe-secret-key
STRIPE_WEBHOOK_SECRET=your-stripe-webhook-secret

# Africa's Talking
AT_API_KEY=your-at-api-key
AT_USERNAME=your-at-username
AT_SHORTCODE=your-at-shortcode

# Cloudflare Tunnel (optional)
CLOUDFLARE_TUNNEL_TOKEN=your-cloudflare-tunnel-token
```

### 3. Database Setup

```bash
# Start PostgreSQL and Redis (using Docker)
docker-compose up -d postgres redis

# Create database
createdb modish_mix

# Run migrations (when available)
alembic upgrade head
```

### 4. Run the Application

```bash
# Development mode
uvicorn app.main:app --reload --host 0.0.0.0 --port 8005

# Or use the main.py
python app/main.py
```

### 4.1 Tunnel the API through Cloudflare (optional)

If you want to expose the local Docker backend at `https://modish.a3slabs.co.ke/api/v1`, configure a Cloudflare tunnel:

1. Create a tunnel in Cloudflare and copy the tunnel token.
2. Set `CLOUDFLARE_TUNNEL_TOKEN` in `.env` (or the appropriate env file).
3. Start the stack:
   ```bash
   docker compose up -d app cloudflared
   ```
4. Ensure your Cloudflare ingress rule forwards the tunnel to `http://app:8000`.

### 5. Access the API

- **API Documentation**: http://localhost:8005/docs
- **ReDoc**: http://localhost:8005/redoc
- **Health Check**: http://localhost:8005/health
- **OpenAPI JSON**: http://localhost:8005/openapi.json

## 🧪 Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=app

# Run specific test file
pytest tests/test_auth.py

# Run with verbose output
pytest -v
```

## 🔧 Development

### Code Quality

```bash
# Format code
black app/ tests/

# Sort imports
isort app/ tests/

# Lint code
flake8 app/ tests/

# Type checking
mypy app/
```

### Database Migrations

```bash
# Create new migration
alembic revision --autogenerate -m "Description of changes"

# Apply migrations
alembic upgrade head

# Rollback migration
alembic downgrade -1
```

## 📊 API Endpoints

### Authentication
- `POST /api/v1/auth/register` - User registration
- `POST /api/v1/auth/login` - User login
- `POST /api/v1/auth/refresh` - Refresh token

### Users
- `GET /api/v1/users/me` - Current user profile
- `PATCH /api/v1/users/me` - Update profile
- `GET /api/v1/users/addresses` - User addresses

### Products
- `GET /api/v1/products` - List products
- `GET /api/v1/products/{id}` - Product details
- `POST /api/v1/admin/products` - Create product (admin)

### Cart
- `GET /api/v1/cart` - Get cart
- `POST /api/v1/cart/items` - Add to cart
- `PATCH /api/v1/cart/items/{id}` - Update cart item

### Orders
- `POST /api/v1/orders/checkout` - Create order
- `GET /api/v1/orders` - List orders
- `GET /api/v1/orders/{id}` - Order details

### Payments
- `POST /api/v1/payments/mpesa` - M-Pesa payment
- `POST /api/v1/payments/stripe` - Stripe payment
- `GET /api/v1/payments/{id}` - Payment status

### Currencies
- `GET /api/v1/currencies` - List currencies
- `POST /api/v1/currencies/convert` - Convert currency

## 🔒 Security Features

- **JWT Authentication**: Secure token-based authentication
- **Rate Limiting**: Per-user and per-endpoint rate limiting
- **CORS Protection**: Configurable cross-origin resource sharing
- **Input Validation**: Pydantic schema validation
- **SQL Injection Protection**: Parameterized queries with SQLAlchemy
- **XSS Protection**: Input sanitization and output encoding

## 🌍 Localization

- **Primary Language**: English
- **Fallback Language**: Swahili
- **Default Currency**: KES (Kenyan Shilling)
- **Timezone**: EAT (East Africa Time)
- **Address Format**: County-based Kenyan addressing

## 📱 Payment Integration

### M-Pesa
- STK Push integration
- Payment confirmation webhooks
- Transaction status tracking
- Refund processing

### Stripe
- International card payments
- Webhook handling
- Multi-currency support

## 📊 Monitoring & Health

- **Health Checks**: Database, Redis, and API status
- **Structured Logging**: JSON format in production
- **Performance Metrics**: Request timing and response codes
- **Error Tracking**: Comprehensive error logging

## 🚀 Deployment

### Docker

```bash
# Build image
docker build -t modish-mix-api .

# Run container
docker run -p 8000:8000 modish-mix-api
```

### Kubernetes

```bash
# Apply manifests
kubectl apply -f k8s/

# Check status
kubectl get pods -n modish-mix
```

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests for new functionality
5. Ensure all tests pass
6. Submit a pull request

## 📄 License

This project is proprietary software developed by A3S Labs for Modish Mix Store.

## 📞 Support

- **Development Team**: A3S Labs
- **Website**: [a3slabs.co.ke](https://a3slabs.co.ke)
- **Contact**: +254724429697
- **Email**: a3slabs@gmail.com

---

**A3S Labs** | Building the future of e-commerce in Kenya and beyond.
