import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.cart import Cart
from app.models.cart_item import CartItem
from app.models.product import Product
from app.models.user import User
from app.schemas.cart import CartItemAdd, CartItemOut, CartOut

router = APIRouter(prefix="/cart", tags=["Cart"])


def _get_or_create_cart(user: User, db: Session) -> Cart:
    """Every user has exactly one cart, created lazily on first use."""
    cart = db.query(Cart).filter(Cart.user_id == user.id).first()
    if not cart:
        cart = Cart(user_id=user.id)
        db.add(cart)
        db.commit()
        db.refresh(cart)
    return cart


def _serialize_cart(cart: Cart, db: Session) -> CartOut:
    items_out: list[CartItemOut] = []
    total_amount = 0.0

    # Refresh from DB to ensure relationships are current after mutations.
    db.refresh(cart)
    for item in cart.items:
        subtotal = float(item.product.price) * item.quantity
        total_amount += subtotal
        items_out.append(
            CartItemOut(
                id=item.id,
                product_id=item.product_id,
                product_name=item.product.name,
                unit_price=float(item.product.price),
                quantity=item.quantity,
                subtotal=subtotal,
            )
        )

    return CartOut(
        id=cart.id,
        user_id=cart.user_id,
        created_at=cart.created_at,
        items=items_out,
        total_amount=total_amount,
    )


@router.post("/add", response_model=CartOut, status_code=status.HTTP_201_CREATED)
def add_to_cart(
    payload: CartItemAdd,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CartOut:
    """
    Add a product to the current user's cart.

    If the product is already in the cart, its quantity is increased
    (existing quantity + requested quantity), always re-validated against
    live stock so the cart can never exceed available stock.
    """
    # Lock the product row for the rest of this transaction so a concurrent
    # add-to-cart/checkout on the same product can't read stale stock and
    # both "pass" a check that, combined, oversells the product.
    # (No-op on SQLite, which the test suite uses — Postgres is the only
    # target that needs the lock, and SQLAlchemy silently ignores
    # with_for_update() on dialects that don't support it.)
    product = (
        db.query(Product).filter(Product.id == payload.product_id).with_for_update().first()
    )
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    cart = _get_or_create_cart(current_user, db)

    existing_item = (
        db.query(CartItem)
        .filter(CartItem.cart_id == cart.id, CartItem.product_id == payload.product_id)
        .first()
    )

    new_quantity = (existing_item.quantity if existing_item else 0) + payload.quantity

    if new_quantity > product.stock_quantity:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Insufficient stock for '{product.name}'. "
                f"Available: {product.stock_quantity}, requested total: {new_quantity}"
            ),
        )

    if existing_item:
        existing_item.quantity = new_quantity
    else:
        db.add(CartItem(cart_id=cart.id, product_id=payload.product_id, quantity=payload.quantity))

    db.commit()
    return _serialize_cart(cart, db)


@router.get("", response_model=CartOut)
def view_cart(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CartOut:
    """View the current user's cart with computed subtotals and total."""
    cart = _get_or_create_cart(current_user, db)
    return _serialize_cart(cart, db)


@router.delete("/item/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_cart_item(
    item_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    """Remove a single item from the current user's cart."""
    cart = _get_or_create_cart(current_user, db)

    item = (
        db.query(CartItem)
        .filter(CartItem.id == item_id, CartItem.cart_id == cart.id)
        .first()
    )
    if not item:
        # Also covers the case where the item exists but belongs to a
        # different user's cart — always returns 404, never leaks ownership info.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")

    db.delete(item)
    db.commit()
