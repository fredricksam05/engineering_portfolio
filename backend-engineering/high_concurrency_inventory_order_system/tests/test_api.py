def create_product(client, stock=5):
    response = client.post("/products", json={
        "sku": "SKU-1",
        "name": "Test Laptop",
        "price_cents": 100000,
        "initial_stock": stock,
    })
    assert response.status_code == 201
    return response.json()


def test_product_creation_and_listing(client):
    product = create_product(client)
    assert product["available_quantity"] == 5
    assert len(client.get("/products").json()) == 1


def test_order_reduces_inventory(client):
    product = create_product(client, stock=3)
    response = client.post(
        "/orders",
        headers={"Idempotency-Key": "order-1"},
        json={"items": [{"product_id": product["id"], "quantity": 2}]},
    )
    assert response.status_code == 201
    assert response.json()["total_cents"] == 200000
    current = client.get(f"/products/{product['id']}").json()
    assert current["available_quantity"] == 1


def test_insufficient_stock_is_rejected(client):
    product = create_product(client, stock=1)
    response = client.post(
        "/orders",
        headers={"Idempotency-Key": "order-too-large"},
        json={"items": [{"product_id": product["id"], "quantity": 2}]},
    )
    assert response.status_code == 409
    assert client.get(f"/products/{product['id']}").json()["available_quantity"] == 1


def test_idempotent_retry_does_not_deduct_twice(client):
    product = create_product(client, stock=5)
    headers = {"Idempotency-Key": "same-request"}
    body = {"items": [{"product_id": product["id"], "quantity": 2}]}
    first = client.post("/orders", headers=headers, json=body)
    second = client.post("/orders", headers=headers, json=body)
    assert first.status_code == second.status_code == 201
    assert first.json()["id"] == second.json()["id"]
    assert second.json()["replayed"] is True
    assert client.get(f"/products/{product['id']}").json()["available_quantity"] == 3


def test_same_idempotency_key_different_body_is_conflict(client):
    product = create_product(client, stock=5)
    headers = {"Idempotency-Key": "reused-key"}
    first = client.post(
        "/orders", headers=headers,
        json={"items": [{"product_id": product["id"], "quantity": 1}]},
    )
    second = client.post(
        "/orders", headers=headers,
        json={"items": [{"product_id": product["id"], "quantity": 2}]},
    )
    assert first.status_code == 201
    assert second.status_code == 409
