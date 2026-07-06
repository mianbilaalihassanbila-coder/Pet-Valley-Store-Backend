"""
Shared SQLAlchemy declarative base.

All ORM models (User, Category, Product, Cart, Order, ...) import Base
from here so that Alembic's autogenerate can discover every model through
a single metadata object.
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
