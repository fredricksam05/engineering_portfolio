# High-Concurrency Inventory and Order Management System

A backend MVP demonstrating safe inventory reservation under concurrent purchase requests.

## Stack
- Python 3.12+
- FastAPI
- PostgreSQL
- SQLAlchemy 2.x
- Pytest
- Docker Compose
- Locust (optional load test)

## Core engineering decisions
1. Inventory is decremented with one conditional SQL `UPDATE ... WHERE available_quantity >= :qty RETURNING ...`.
2. The decrement and order creation happen in one database transaction.
3. PostgreSQL is the source of truth. Redis is deliberately not used for stock correctness.
4. An idempotency key prevents a client retry from creating a second order.
5. The concurrency test fires many independent HTTP requests at the same product.

## Run locally with Docker
```bash
docker compose up --build
```
API docs: http://localhost:8000/docs
Health: http://localhost:8000/health

## Create a demo product
```bash
curl -X POST http://localhost:8000/products \
  -H "Content-Type: application/json" \
  -d '{"sku":"LAPTOP-001","name":"Engineering Laptop","price_cents":650000,"initial_stock":10}'
```

## Place an order
Use a new idempotency key for each distinct purchase:
```bash
curl -X POST http://localhost:8000/orders \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: customer-123-cart-001" \
  -d '{"items":[{"product_id":1,"quantity":1}]}'
```

Repeat the exact same request with the same key: the original order is returned.
Reusing the same key with a different request body returns HTTP 409.

## Run tests
Install dependencies in a virtual environment, then:
```bash
pip install -r requirements.txt
pytest -q
```
The unit/API tests use SQLite for portability. **SQLite does not prove PostgreSQL row-locking/concurrency behaviour.** Use the included concurrency script against the Docker PostgreSQL-backed API for the real demonstration.

## Run the concurrency demonstration
After creating a product with 10 units, run:
```bash
pip install requests
python scripts/concurrency_demo.py --url http://localhost:8000 --product-id 1 --requests 100 --quantity 1
```
Expected: 10 accepted orders and 90 insufficient-stock responses (assuming the product starts with exactly 10 units and no other orders are placed).

## Limitations
This is a focused portfolio MVP, not a complete commerce platform. It does not integrate a real payment provider, implement refunds, or claim distributed-system guarantees beyond the tested PostgreSQL transaction boundary.
