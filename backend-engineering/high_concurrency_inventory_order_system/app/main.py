from fastapi import Depends, FastAPI, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.database import Base, engine, get_db
from app.models import Product
from app.schemas import ProductCreate, ProductOut, OrderCreate, OrderOut, OrderItemOut
from app.services import place_order, OutOfStock, ProductNotFound, IdempotencyConflict

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="High-Concurrency Inventory and Order Management",
    version="1.0.0",
    description="A portfolio backend demonstrating transactional inventory reservation.",
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/products", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
def create_product(payload: ProductCreate, db: Session = Depends(get_db)):
    product = Product(
        sku=payload.sku,
        name=payload.name,
        price_cents=payload.price_cents,
        available_quantity=payload.initial_stock,
    )
    db.add(product)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(status_code=409, detail="SKU already exists or product could not be created")
    db.refresh(product)
    return product


@app.get("/products", response_model=list[ProductOut])
def list_products(db: Session = Depends(get_db)):
    return list(db.scalars(select(Product).order_by(Product.id)))


@app.get("/products/{product_id}", response_model=ProductOut)
def get_product(product_id: int, db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


@app.post("/orders", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def create_order(
    payload: OrderCreate,
    idempotency_key: str = Header(alias="Idempotency-Key", min_length=1, max_length=128),
    db: Session = Depends(get_db),
):
    try:
        order, replayed = place_order(db, payload.items, idempotency_key)
    except ProductNotFound:
        raise HTTPException(status_code=404, detail="One or more products do not exist")
    except OutOfStock:
        raise HTTPException(status_code=409, detail="Insufficient inventory")
    except IdempotencyConflict:
        raise HTTPException(status_code=409, detail="Idempotency-Key was already used with a different request")

    return OrderOut(
        id=order.id,
        status=order.status,
        total_cents=order.total_cents,
        items=[
            OrderItemOut(
                product_id=item.product_id,
                quantity=item.quantity,
                unit_price_cents=item.unit_price_cents,
            )
            for item in order.items
        ],
        replayed=replayed,
    )


@app.get("/orders/{order_id}", response_model=OrderOut)
def get_order(order_id: int, db: Session = Depends(get_db)):
    from sqlalchemy.orm import selectinload
    from app.models import Order
    order = db.scalar(
        select(Order).options(selectinload(Order.items)).where(Order.id == order_id)
    )
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return OrderOut(
        id=order.id,
        status=order.status,
        total_cents=order.total_cents,
        items=[
            OrderItemOut(
                product_id=item.product_id,
                quantity=item.quantity,
                unit_price_cents=item.unit_price_cents,
            )
            for item in order.items
        ],
    )
