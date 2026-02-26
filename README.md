# Modish Mix Backend API

FastAPI backend for the Modish Mix ecommerce platform (storefront + admin console), with M-Pesa payments, WorkOS authentication flows, and admin operations endpoints.

## Stack

- FastAPI
- SQLAlchemy 2.x (async) + `asyncpg`
- PostgreSQL
- Redis
- Alembic
- Docker / Docker Compose

## Core Capabilities

- Catalog, categories, cart, orders, and user profile APIs
- M-Pesa STK push payments + callback handling
- Payment status sync/reconciliation endpoints (for pending/processing recovery)
- WorkOS OAuth / SSO callback flows
- JWT token issuance/refresh
- Admin endpoints for products, orders, and payments operations
- CORS, rate-limiting/security middleware, structured logging

## Repository Layout

```text
backend/
├── app/
│   ├── api/           # FastAPI endpoints and routers
│   ├── core/          # config, logging, security
│   ├── db/            # engine/session setup
│   ├── models/        # SQLAlchemy models
│   ├── schemas/       # Pydantic schemas
│   ├── services/      # external integrations (M-Pesa, WorkOS, etc.)
│   └── ...
├── alembic/
├── docker-compose.yml
├── docker-compose.production.yml
├── requirements.txt
└── README.md
```

## Prerequisites

- Python 3.12+
- PostgreSQL 14+
- Redis 6+
- Docker / Docker Compose (optional, but recommended for local stack)

## Local Development

### Option A: Python virtualenv

```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Run the API:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8005
```

### Option B: Docker Compose

```bash
cd backend
docker compose up --build
```

## Environment Configuration

Use the provided env templates/examples in the repo (for local, docker, and production variants), then set the required values.

Minimum local settings typically include:

```env
ENVIRONMENT=development
DEBUG=true
SECRET_KEY=change-me
DATABASE_URL=postgresql+asyncpg://postgres:password@localhost:5432/modish_mix
REDIS_URL=redis://localhost:6379/0
BACKEND_BASE_URL=http://localhost:8005
```

### WorkOS (OAuth / SSO)

Configure WorkOS if using social sign-in / SSO:

```env
WORKOS_API_KEY=your_workos_api_key
WORKOS_CLIENT_ID=your_workos_client_id
WORKOS_REDIRECT_URI=http://localhost:8005/api/v1/auth/workos/callback
```

(SSO settings may require additional organization/connection parameters depending on your setup.)

### M-Pesa

```env
MPESA_CONSUMER_KEY=...
MPESA_CONSUMER_SECRET=...
MPESA_PASSKEY=...
MPESA_SHORTCODE=...
MPESA_CALLBACK_URL=https://modish.a3slabs.co.ke/api/v1/payments/mpesa/callback
```

## Database Setup / Migrations

```bash
cd backend
alembic upgrade head
```

Run this after pulling backend changes, especially when payment/order schema changes are introduced. Missing migrations can cause runtime errors like missing `payments` table.

## API Access (local default)

- Swagger UI: `http://localhost:8005/docs`
- ReDoc: `http://localhost:8005/redoc`
- Health: `http://localhost:8005/health`
- OpenAPI JSON: `http://localhost:8005/openapi.json`

## Auth Endpoints (high-use)

### Password/JWT

- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `POST /api/v1/auth/refresh`

### WorkOS

- `GET /api/v1/auth/workos/login`
- `GET /api/v1/auth/workos/callback`
- `GET /api/v1/auth/workos/debug`
- `GET /api/v1/auth/workos/sso/login`
- `GET /api/v1/auth/workos/sso/callback`

## Payments Endpoints (high-use)

- `POST /api/v1/payments/mpesa` (initiate STK push)
- `POST /api/v1/payments/mpesa/callback` (Safaricom callback)
- `GET /api/v1/payments/{payment_id}` (payment status)
- `POST /api/v1/payments/mpesa/{payment_id}/sync` (manual/status sync for stuck processing payments)
- `GET /api/v1/payments/order/{order_id}` (payments tied to order)

## CORS Notes

Ensure storefront/admin origins are allowed in backend config for browser calls (examples currently used):

- `https://modish.a3slabs.co.ke`
- `https://modish-storefront.vercel.app`

## Testing / Quality

```bash
pytest
pytest -v
# optional
pytest --cov=app
```

Common tooling (if configured in your environment):

```bash
black app tests
isort app tests
flake8 app tests
mypy app
```

## Operational Notes

- M-Pesa payments may remain in `processing` until callback delivery or manual sync succeeds.
- The admin console (`modish-super`) includes dedicated payments list/detail pages to inspect transaction metadata and tied orders.
- WorkOS callback flows can create/verify users and then issue tokens consumed by the storefront/admin apps.
