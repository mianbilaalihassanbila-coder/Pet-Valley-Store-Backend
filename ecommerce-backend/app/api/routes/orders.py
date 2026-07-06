import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.cart import Cart
from app.models.cart_item import CartItem
from app.models.order import Order
from app.models.order_item import OrderItem
from app.models.product import Product
from app.models.user import User
from app.schemas.order import OrderItemOut, OrderOut

router = APIRouter(prefix="/orders", tags=["Orders"])


def _serialize_order(order: Order) -> OrderOut:
    items_out = [
        OrderItemOut(
            id=item.id,
            product_id=item.product_id,
            product_name=item.product.name,
            quantity=item.quantity,
            price=float(item.price),
            subtotal=float(item.price) * item.quantity,
        )
        for item in order.items
    ]
    return OrderOut(
        id=order.id,
        user_id=order.user_id,
        total_amount=float(order.total_amount),
        status=order.status,
        created_at=order.created_at,
        items=items_out,
    )


@router.post("/create", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def create_order(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OrderOut:
    """
    Checkout: convert the current user's cart into an Order.

    Steps (all-or-nothing, single DB transaction):
      1. Validate the cart is not empty.
      2. For each item: lock the product row, re-validate stock (it may have
         changed since the item was added to the cart), snapshot its price,
         and deduct the purchased quantity — all under the row lock so a
         concurrent request on the same product can't oversell it.
      3. Empty the cart.
    """
    cart = db.query(Cart).filter(Cart.user_id == current_user.id).first()
    if not cart or not cart.items:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Your cart is empty")

    try:
        total_amount = 0.0
        order = Order(user_id=current_user.id, total_amount=0)
        db.add(order)
        db.flush()  # assigns order.id without committing yet

        for cart_item in cart.items:
            # Lock the product row for the duration of this transaction so
            # a concurrent checkout/add-to-cart on the same product can't
            # read stale stock — without this, two simultaneous checkouts
            # could each pass the stock check and jointly oversell.
            product = (
                db.query(Product)
                .filter(Product.id == cart_item.product_id)
                .with_for_update()
                .first()
            )
            if not product:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"A product in your cart no longer exists (id: {cart_item.product_id})",
                )
            if cart_item.quantity > product.stock_quantity:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"Insufficient stock for '{product.name}'. "
                        f"Available: {product.stock_quantity}, requested: {cart_item.quantity}"
                    ),
                )

            order_item = OrderItem(
                order_id=order.id,
                product_id=product.id,
                quantity=cart_item.quantity,
                price=product.price,  # snapshot the price at purchase time
            )
            db.add(order_item)
            total_amount += float(product.price) * cart_item.quantity

            # Deduct stock now that the order is confirmed.
            product.stock_quantity -= cart_item.quantity

        order.total_amount = total_amount

        # Empty the cart now that it has been converted into an order.
        for cart_item in list(cart.items):
            db.delete(cart_item)

        db.commit()
    except Exception:
        db.rollback()
        raise

    db.refresh(order)
    return _serialize_order(order)


@router.get("", response_model=list[OrderOut])
def list_my_orders(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[OrderOut]:
    """List all orders placed by the current user, most recent first."""
    orders = (
        db.query(Order)
        .filter(Order.user_id == current_user.id)
        .order_by(Order.created_at.desc())
        .all()
    )
    return [_serialize_order(order) for order in orders]


@router.get("/{order_id}", response_model=OrderOut)
def get_order(
    order_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OrderOut:
    """Get a single order belonging to the current user."""
    order = (
        db.query(Order)
        .filter(Order.id == order_id, Order.user_id == current_user.id)
        .first()
    )
    if not order:
        # Also covers "order exists but belongs to someone else" — always 404,
        # never reveals whether the order exists for another user.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return _serialize_order(order)
