# E-Commerce Backend API (FastAPI + PostgreSQL)

Production-style E-Commerce Backend API.
**Current Status: Phase 5 — Finalization, Testing & Production Readiness** ✅
**ALL 5 PHASES COMPLETE.**

---

## Phase 5 — Third Update: Product Image Upload

Added actual file-upload support for product images (previously there was no
way to attach a picture to a product):

- **`POST /products/{id}/image`** (admin only, `multipart/form-data`, field name `file`)
  — uploads/replaces a product's image. Accepts JPEG, PNG, or WEBP, up to
  `MAX_IMAGE_SIZE_MB` (default 5MB). The file is saved to disk under
  `UPLOAD_DIR` (default `uploads/products`) with a randomly generated
  filename (never the client's original filename — avoids path-traversal and
  collisions), and the product's `image_url` is set to the path it's served
  from (e.g. `/uploads/products/<uuid>.png`).
- **`DELETE /products/{id}/image`** (admin only) — removes a product's image.
- Deleting a product now also deletes its uploaded image file from disk.
- Uploaded images are served as static files via a `/uploads` mount
  (configured in `app/main.py`), so the `image_url` returned by the API is a
  path you can load directly, e.g. `http://127.0.0.1:8000/uploads/products/abc123.png`.
- **Security:** the upload is validated against its actual file bytes (magic
  numbers), not just the client-supplied `Content-Type` header — this
  prevents someone spoofing the header to get a non-image file (e.g. HTML/JS)
  saved and served back from the static path.
- New settings in `.env` (both have sane defaults, so existing `.env` files
  don't need to change): `UPLOAD_DIR`, `MAX_IMAGE_SIZE_MB`.
- New migration `0005_add_product_image_url.py` adds the nullable
  `image_url` column to `products`. **Run `alembic upgrade head` again** to
  apply it to an existing database.
- New tests in `tests/test_products.py` cover: successful upload, non-admin
  rejected, non-image content rejected (even with a spoofed image
  Content-Type), disallowed content type rejected, and image removal.

⚠️ **Deployment note:** this saves images to local disk under `uploads/`.
That's fine for local development or a single always-on server, but on
platforms with ephemeral/read-only filesystems (e.g. many serverless/PaaS
deployments), uploaded files will be lost on restart/redeploy. For that kind
of deployment, swap the save/serve logic in `app/api/routes/products.py` and
`app/main.py` for an object storage service (S3-compatible, etc.) instead.

---

## Phase 5 — Second Review Pass (this round)

A second, independent line-by-line review of the whole codebase was done on top of
the Phase 5 work below. It found and fixed three real correctness/hardening gaps:

1. **Email case-sensitivity bug.** `user@example.com` and `User@Example.com` were
   stored/compared as different strings, so the "email already registered" check
   could be bypassed, and a user could lock themselves out by logging in with
   different casing than they registered with. Fixed by normalizing (`strip().lower()`)
   email in both `UserRegister` and `UserLogin` schemas. Covered by new tests
   `test_register_duplicate_email_different_case_rejected` and
   `test_login_with_different_email_case_succeeds`.
2. **Unbounded pagination.** `GET /products` and `GET /categories` accepted any
   `limit`/`skip` value, so a caller could request an arbitrarily large result set
   in one query. Fixed with `Query(ge=..., le=...)` bounds (`limit` capped at 100).
   Covered by new tests `test_list_products_rejects_oversized_limit` /
   `test_list_products_rejects_negative_skip`.
3. **Stock race condition.** `POST /cart/add` and `POST /orders/create` read a
   product's `stock_quantity`, decided whether there was enough stock, and only
   then wrote the new value — with no row lock in between. Under concurrent
   requests for the same product, two requests could both read the same stock
   figure and both succeed, jointly overselling. Fixed by adding
   `.with_for_update()` when loading the product row in both endpoints, so the
   read-check-write happens atomically per product on Postgres. (This is a no-op
   on SQLite, which is what the test suite runs against, so behavior there is
   unchanged.)

Also wired the previously-unused `DEBUG` setting into the `FastAPI(...)` app
instantiation so it actually does something if set.

⚠️ **Same limitation as before applies:** this sandbox still has no network
access, so the updated test suite could not actually be executed here — only
syntax-checked (`python -m py_compile` on every file) and reviewed by hand
against the route logic. Please run `pytest` locally to confirm the full suite
(including the 3 new tests above) passes before deploying.

---

## Phase 5 Contents

**1. Global error handling (`app/core/exceptions.py`)**
- Every error response now has one consistent shape: `{"detail": "..."}` (or `{"detail": "...", "errors": [...]}` for validation errors)
- Pydantic validation errors are simplified into a clean `field` + `message` list instead of FastAPI's default verbose format
- Any unexpected/unhandled exception is caught, logged server-side, and returns a generic `500` — **internal error details/stack traces are never leaked to the client**

**2. Security hardening**
- CORS middleware added, configurable via `CORS_ORIGINS` in `.env` (comma-separated; `*` for local dev only)
- App **refuses to start** if `APP_ENV=production` and `SECRET_KEY` is missing, a known placeholder, or under 32 characters — prevents accidentally deploying with a weak JWT signing key
- Re-confirmed: Argon2 hashing (no bcrypt 72-byte issue), single-field Swagger `Authorize` (`HTTPBearer`), strict Pydantic input validation everywhere, generic login error messages (no user enumeration), ownership checks on cart/orders returning 404 instead of 403 (no data leakage about other users)
- Emails are normalized to lowercase before storage/lookup (see review pass above)
- Product stock updates use row-level locking (`with_for_update`) to prevent overselling under concurrent requests (see review pass above)

**3. Alembic migrations — final review**
- Clean, linear history: `0001` → `0002` → `0003` → `0004`, each with a working `downgrade()`
- No changes needed; confirmed consistent with all models

**4. Automated tests (`tests/`)** — new
- Full `pytest` suite covering **all 5 modules end-to-end**: registration/login/profile, categories, products, cart, and the full checkout flow
- Uses an isolated in-memory SQLite database per test (via dependency override) — no PostgreSQL needed just to run the test suite
- Includes a dedicated regression test for the old bcrypt "72 bytes" bug (`test_register_long_password_does_not_crash`) and admin-permission / ownership-isolation tests
- Run with:
  ```bash
  pip install -r requirements-dev.txt
  pytest
  ```
- ⚠️ **Note:** these tests were written and syntax-verified in this environment, but could not be executed here (no network access to install FastAPI/pytest in this sandbox). Please run `pytest` yourself after installing `requirements-dev.txt` to confirm everything passes on your machine.

**5. Code quality**
- `pyproject.toml` adds `black` (formatting) and `ruff` (linting) configuration
  ```bash
  black app tests
  ruff check app tests
  ```

**6. Git & GitHub setup**
- `.gitignore` already excludes `.env`, `venv/`, `__pycache__/`, etc.
- To publish:
  ```bash
  git init
  git add .
  git commit -m "Initial commit: E-Commerce Backend API (Phases 1-5)"
  git branch -M main
  git remote add origin <your-github-repo-url>
  git push -u origin main
  ```

**7. Admin promotion helper**
- Since there is intentionally **no public API to self-promote to admin** (that would be a security hole), use:
  ```bash
  python -m scripts.promote_admin user@example.com
  ```

---

## Phase 4 Contents

- `orders` table: `id, user_id, total_amount, status, created_at` (`status`: pending / completed / cancelled)
- `order_items` table: `id, order_id, product_id, quantity, price` (price is **snapshotted** at
  purchase time, so a later product price change never rewrites past orders)
- Alembic migration `0004_create_orders_tables.py`
- APIs (require a logged-in user's Access Key):
  - `POST /orders/create` — checkout: converts the current user's cart into an Order
  - `GET /orders` — list all orders placed by the current user
  - `GET /orders/{id}` — view a single order (only if it belongs to the current user)
- **Checkout flow (`POST /orders/create`):**
  1. Reject if the cart is empty
  2. Re-validate stock for every cart item (stock may have changed since it was added)
  3. Create the Order + Order Items, snapshotting each product's current price
  4. Deduct the purchased quantity from each product's `stock_quantity`
  5. Empty the cart
  6. All of the above happens in a single DB transaction — if anything fails, everything
     rolls back and no partial order/stock-deduction is left behind
- **Ownership enforcement:** a user can only see their own orders; requesting someone
  else's order id returns 404 (never reveals that it belongs to another user)

---

## Phase 3 Contents

- `cart` table: `id, user_id, created_at` (one cart per user, created automatically on first use)
- `cart_items` table: `id, cart_id, product_id, quantity`
- Alembic migration `0003_create_cart_tables.py`
- APIs (all require a logged-in user's **Access Key** — any role, not just admin):
  - `POST /cart/add` — add a product to the cart, or increase its quantity if already present
  - `GET /cart` — view the current user's cart with per-item subtotal and cart total
  - `DELETE /cart/item/{item_id}` — remove a single item from the cart
- **Stock validation:** adding to cart is always checked against the product's live
  `stock_quantity`; the requested total (existing + new) can never exceed what's in stock
- **Ownership enforcement:** a user can only ever see/modify their own cart — the cart is
  looked up from the authenticated user's token, never from a client-supplied id, and
  `DELETE /cart/item/{id}` returns 404 (not 403) for another user's item so cart contents
  of other users are never revealed

---

## Phase 2 Contents

- `categories` table: `id, name, description, created_at`
- `products` table: `id, name, description, price, stock_quantity, image_url, category_id, created_at`
- Product → Category relationship (FK with `ON DELETE CASCADE`)
- Alembic migration `0002_create_categories_products_tables.py`
- APIs:
  - `POST /categories`, `GET /categories`, `GET /categories/{id}`, `PUT /categories/{id}`, `DELETE /categories/{id}`
  - `POST /products`, `GET /products`, `GET /products/{id}`, `PUT /products/{id}`, `DELETE /products/{id}`
- **Access rule (assumption, confirm if you want it different):** `GET` endpoints are public
  (no Access Key needed) so customers can browse the catalog; `POST` / `PUT` / `DELETE`
  require an **admin** Access Key via the same `require_admin` dependency built in Phase 1.
- Duplicate category names rejected (409), invalid `category_id` on a product rejected (404)
- `GET /products` supports optional `?category_id=` filter + `skip`/`limit` pagination

---

## Phase 1 Contents

- Project folder structure (modular, production-style)
- PostgreSQL connection via SQLAlchemy 2.0
- Alembic migrations (initial `users` table migration included)
- `users` table: `id, full_name, email, password_hash, role, created_at`
- **Argon2** password hashing (permanent fix for the old
  `"Password must be at most 72 bytes"` bcrypt error — Argon2 has no such limit)
- JWT-based authentication ("Access Key")
- **Single-field Swagger Authorize** via `HTTPBearer` (no username/password/
  client_id/scopes fields — just paste the Access Key)
- APIs:
  - `POST /register`
  - `POST /login`
  - `GET /profile`
- Role-based foundation (`admin` / `user`) ready for Phase 2 onward

---

## Setup

```bash
# 1. Create virtual environment
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env
# edit .env -> set DATABASE_URL and SECRET_KEY

# 4. Create the database (PostgreSQL must be running)
createdb ecommerce_db

# 5. Run migrations
alembic upgrade head

# 6. Run the API
uvicorn app.main:app --reload
```

Open: http://127.0.0.1:8000/docs

---

## How Authorization Works (Swagger)

1. `POST /register` → create an account.
2. `POST /login` → copy the `access_token` value from the response (this is your **Access Key**).
3. Click **Authorize** (top-right, single lock icon) → **one field only** appears → paste the Access Key → **Authorize**.
4. Now call `GET /profile` or any protected endpoint — it just works.

To make a user an **admin**, update their `role` column to `admin` directly in the
database for now (a dedicated admin-promotion flow is out of scope for Phase 1).

---

## Project Structure

```
app/
├── main.py                # FastAPI app entrypoint
├── core/
│   ├── config.py           # Environment-driven settings
│   └── security.py         # Argon2 hashing + JWT helpers
├── db/
│   ├── base.py             # SQLAlchemy declarative Base
│   └── session.py          # Engine, SessionLocal, get_db dependency
├── core/
│   ├── config.py            # Environment-driven settings + prod safety check
│   ├── security.py          # Argon2 hashing + JWT helpers
│   └── exceptions.py        # Global exception handlers
├── models/
│   ├── user.py              # User ORM model
│   ├── category.py          # Category ORM model
│   ├── product.py           # Product ORM model
│   ├── cart.py              # Cart ORM model
│   ├── cart_item.py         # CartItem ORM model
│   ├── order.py             # Order ORM model
│   └── order_item.py        # OrderItem ORM model
├── schemas/
│   ├── user.py               # Register / Login / Profile schemas
│   ├── token.py               # Token (Access Key) response schema
│   ├── category.py            # Category Create/Update/Out schemas
│   ├── product.py             # Product Create/Update/Out schemas
│   ├── cart.py                 # Cart/CartItem schemas
│   └── order.py                # Order/OrderItem schemas
└── api/
    ├── deps.py              # get_current_user, require_admin (HTTPBearer)
    └── routes/
        ├── auth.py          # /register /login /profile
        ├── categories.py    # /categories CRUD
        ├── products.py      # /products CRUD
        ├── cart.py          # /cart/add /cart /cart/item/{id}
        └── orders.py        # /orders/create /orders /orders/{id}

alembic/
├── env.py
├── script.py.mako
└── versions/
    ├── 0001_create_users_table.py
    ├── 0002_create_categories_products_tables.py
    ├── 0003_create_cart_tables.py
    └── 0004_create_orders_tables.py

tests/
├── conftest.py              # Shared fixtures + in-memory SQLite test DB
├── test_auth.py
├── test_categories.py
├── test_products.py
├── test_cart.py
└── test_orders.py

scripts/
└── promote_admin.py         # CLI: promote a user to admin

pyproject.toml                # pytest / black / ruff config
requirements-dev.txt           # test + lint dependencies
```

---

## Errors Fixed From the Previous Project

| Old Problem | Fix Applied |
|---|---|
| `Password must be at most 72 bytes` (bcrypt limit) | Switched to **Argon2** hashing, which has no byte-length restriction |
| Multiple fields shown in Swagger's Authorize popup | Switched from `OAuth2PasswordBearer` to **`HTTPBearer`**, which renders exactly one field |
| Inconsistent password validation errors | Centralized, clear Pydantic validators in `schemas/user.py` (min 8 / max 128 chars, requires upper/lower/digit) |
| Vague authentication failures | Consistent `401 Unauthorized` with clear `detail` messages, generic on login to prevent user enumeration |

---

## Project Status

✅ All 5 phases complete — this is the full, final delivery of the project as scoped.
