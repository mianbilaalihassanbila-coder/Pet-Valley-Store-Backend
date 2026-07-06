from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import auth, cart, categories, orders, products
from app.core.config import settings
from app.core.exceptions import register_exception_handlers

app = FastAPI(
    title=settings.APP_NAME,
    debug=settings.DEBUG,
    description=(
        "Production-style E-Commerce Backend API built with FastAPI + PostgreSQL.\n\n"
        "**How to authenticate in this Swagger UI:**\n"
        "1. Call `POST /login` with your email & password.\n"
        "2. Copy the `access_token` value from the response (this is your Access Key).\n"
        "3. Click the **Authorize** button (top right) — it has a single field. "
        "Paste the Access Key there and confirm.\n"
        "4. All protected endpoints will now work."
    ),
    version="1.0.0",
)

# ---------------------------------------------------------------------
# CORS
# ---------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------
# Global exception handlers (consistent error shape, no leaked internals)
# ---------------------------------------------------------------------
register_exception_handlers(app)

# ---------------------------------------------------------------------
# Static file serving for uploaded product images.
# UPLOAD_DIR (default "uploads/products") lives under a top-level "uploads/"
# folder, which is mounted here at /uploads — so a product's image_url of
# "/uploads/products/<file>.jpg" resolves directly to the file on disk.
# The directory is created on startup so this never fails on a fresh clone.
# ---------------------------------------------------------------------
_uploads_root = Path("uploads")
_uploads_root.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=_uploads_root), name="uploads")

# ---------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------
app.include_router(auth.router)
app.include_router(categories.router)
app.include_router(products.router)
app.include_router(cart.router)
app.include_router(orders.router)


@app.get("/", tags=["Health"])
def health_check() -> dict[str, str]:
    """Simple health-check endpoint."""
    return {"status": "ok", "app": settings.APP_NAME, "environment": settings.APP_ENV}
