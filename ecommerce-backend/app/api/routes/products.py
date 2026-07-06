import os
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.config import settings
from app.db.session import get_db
from app.models.category import Category
from app.models.product import Product
from app.models.user import User
from app.schemas.product import ProductCreate, ProductOut, ProductUpdate

router = APIRouter(prefix="/products", tags=["Products"])

# Product image uploads
_ALLOWED_IMAGE_CONTENT_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}
_MAX_IMAGE_BYTES = settings.MAX_IMAGE_SIZE_MB * 1024 * 1024


def _upload_dir() -> Path:
    upload_dir = Path(settings.UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)
    return upload_dir


def _image_url_for(filename: str) -> str:
    """
    Build the public URL for an uploaded file, based on UPLOAD_DIR — so this
    stays correct even if UPLOAD_DIR is reconfigured, rather than hardcoding
    "/uploads/products/...". main.py mounts the top-level "uploads" folder at
    the "/uploads" URL prefix, and UPLOAD_DIR is expected to live under it.
    """
    relative = Path(settings.UPLOAD_DIR).as_posix().removeprefix("uploads").strip("/")
    return f"/uploads/{relative}/{filename}" if relative else f"/uploads/{filename}"


def _delete_image_file(image_url: str | None) -> None:
    """Best-effort delete of a previously uploaded image file. Never raises —
    a missing/already-deleted file on disk should never block an API request."""
    if not image_url:
        return
    filename = Path(image_url).name
    filepath = _upload_dir() / filename
    try:
        if filepath.is_file():
            os.remove(filepath)
    except OSError:
        pass


def _sniff_image_extension(contents: bytes) -> str | None:
    """
    Detect the real image format from its magic bytes, rather than trusting
    the client-supplied Content-Type header (which is easy to spoof — e.g.
    uploading an .html/.js file with Content-Type: image/png would otherwise
    get saved and served back from the static /uploads path).
    """
    if contents.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if contents.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if contents[:4] == b"RIFF" and contents[8:12] == b"WEBP":
        return ".webp"
    return None


def _get_product_or_404(product_id: uuid.UUID, db: Session) -> Product:
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return product


def _ensure_category_exists(category_id: uuid.UUID, db: Session) -> None:
    if not db.query(Category).filter(Category.id == category_id).first():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Category not found for the given category_id",
        )


@router.post("", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
def create_product(
    payload: ProductCreate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> Product:
    """Create a new product. Admin only."""
    _ensure_category_exists(payload.category_id, db)

    product = Product(**payload.model_dump())
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


@router.get("", response_model=list[ProductOut])
def list_products(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    category_id: uuid.UUID | None = None,
    db: Session = Depends(get_db),
) -> list[Product]:
    """List all products, optionally filtered by category_id. Public endpoint."""
    query = db.query(Product)
    if category_id is not None:
        query = query.filter(Product.category_id == category_id)
    return query.offset(skip).limit(limit).all()


@router.get("/{product_id}", response_model=ProductOut)
def get_product(product_id: uuid.UUID, db: Session = Depends(get_db)) -> Product:
    """Get a single product by id. Public endpoint."""
    return _get_product_or_404(product_id, db)


@router.put("/{product_id}", response_model=ProductOut)
def update_product(
    product_id: uuid.UUID,
    payload: ProductUpdate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> Product:
    """Update a product. Admin only."""
    product = _get_product_or_404(product_id, db)

    update_data = payload.model_dump(exclude_unset=True)
    if "category_id" in update_data:
        _ensure_category_exists(update_data["category_id"], db)

    for field, value in update_data.items():
        setattr(product, field, value)

    db.commit()
    db.refresh(product)
    return product


@router.post("/{product_id}/image", response_model=ProductOut)
async def upload_product_image(
    product_id: uuid.UUID,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> Product:
    """
    Upload (or replace) a product's image. Admin only.

    Accepts JPEG, PNG, or WEBP, up to MAX_IMAGE_SIZE_MB (default 5MB). The
    file is saved to disk under UPLOAD_DIR with a random filename (never the
    client-supplied filename, to avoid path-traversal / collision issues),
    and served back via the static `/uploads` mount. Replacing an existing
    image deletes the old file from disk.
    """
    product = _get_product_or_404(product_id, db)

    content_type = (file.content_type or "").lower()
    if content_type not in _ALLOWED_IMAGE_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only JPEG, PNG, or WEBP images are allowed",
        )

    contents = await file.read()
    if len(contents) > _MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Image too large. Maximum size is {settings.MAX_IMAGE_SIZE_MB}MB",
        )
    if len(contents) == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty")

    # Trust the actual file bytes over the client-supplied Content-Type —
    # see _sniff_image_extension's docstring for why.
    extension = _sniff_image_extension(contents)
    if extension is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File content does not match a valid JPEG, PNG, or WEBP image",
        )

    old_image_url = product.image_url

    filename = f"{uuid.uuid4().hex}{extension}"
    filepath = _upload_dir() / filename
    with open(filepath, "wb") as f:
        f.write(contents)

    product.image_url = _image_url_for(filename)
    db.commit()
    db.refresh(product)

    # Only remove the old file after the new one is safely committed.
    _delete_image_file(old_image_url)

    return product


@router.delete("/{product_id}/image", response_model=ProductOut)
def remove_product_image(
    product_id: uuid.UUID,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> Product:
    """Remove a product's image (if any). Admin only."""
    product = _get_product_or_404(product_id, db)

    _delete_image_file(product.image_url)
    product.image_url = None
    db.commit()
    db.refresh(product)
    return product


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(
    product_id: uuid.UUID,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> None:
    """Delete a product (and its uploaded image, if any). Admin only."""
    product = _get_product_or_404(product_id, db)
    _delete_image_file(product.image_url)
    db.delete(product)
    db.commit()
