import hashlib
import json
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.models import Order, OrderItem, Product


class OutOfStock(Exception):
    pass


class ProductNotFound(Exception):
    pass


class IdempotencyConflict(Exception):
    pass


def fingerprint_order(items) -> str:
    combined = {}
    for item in items:
        combined[item.product_id] = combined.get(item.product_id, 0) + item.quantity
    canonical = [{"product_id": pid, "quantity": qty} for pid, qty in sorted(combined.items())]
    return hashlib.sha256(json.dumps(canonical, separators=(",", ":")).encode()).hexdigest()


def place_order(db: Session, items, idempotency_key: str):
    fingerprint = fingerprint_order(items)
    combined = {}
    for item in items:
        combined[item.product_id] = combined.get(item.product_id, 0) + item.quantity

    try:
        # Start the transaction before the first query. SQLAlchemy otherwise
        # autobegins a transaction on the first SELECT.
        with db.begin():
            existing = db.scalar(
                select(Order).where(Order.idempotency_key == idempotency_key)
            )
            if existing:
                if existing.request_fingerprint != fingerprint:
                    raise IdempotencyConflict()
                return existing, True

            total = 0
            order_lines = []

            # Stable product ordering reduces deadlock risk for multi-product orders.
            for product_id, quantity in sorted(combined.items()):
                # Atomic conditional UPDATE: stock can never drop below zero.
                result = db.execute(
                    update(Product)
                    .where(
                        Product.id == product_id,
                        Product.available_quantity >= quantity,
                    )
                    .values(available_quantity=Product.available_quantity - quantity)
                    .returning(Product.id, Product.price_cents)
                ).first()

                if result is None:
                    product_exists = db.scalar(
                        select(Product.id).where(Product.id == product_id)
                    )
                    if product_exists is None:
                        raise ProductNotFound()
                    raise OutOfStock()

                total += result.price_cents * quantity
                order_lines.append(
                    OrderItem(
                        product_id=product_id,
                        quantity=quantity,
                        unit_price_cents=result.price_cents,
                    )
                )

            order = Order(
                status="CONFIRMED",
                total_cents=total,
                idempotency_key=idempotency_key,
                request_fingerprint=fingerprint,
                items=order_lines,
            )
            db.add(order)
            db.flush()

        db.refresh(order)
        return order, False

    except IntegrityError:
        # A concurrent retry may win the unique-key race. The losing
        # transaction (including its inventory changes) has been rolled back.
        db.rollback()
        winner = db.scalar(
            select(Order).where(Order.idempotency_key == idempotency_key)
        )
        if winner:
            if winner.request_fingerprint != fingerprint:
                raise IdempotencyConflict()
            return winner, True
        raise
