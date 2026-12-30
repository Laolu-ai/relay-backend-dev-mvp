from datetime import datetime, timezone
from sqlalchemy import DateTime, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from app.config import settings

connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


class Shop(Base):
    __tablename__ = "shops"

    shop_domain: Mapped[str] = mapped_column(String(255), primary_key=True)
    access_token: Mapped[str] = mapped_column(Text, nullable=False)
    scopes: Mapped[str] = mapped_column(Text, default="read_orders,read_customers,read_products,read_content")
    installed_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))


class Escalation(Base):
    __tablename__ = "escalations"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    shop_domain: Mapped[str] = mapped_column(String(255), index=True)
    customer_email: Mapped[str] = mapped_column(String(255))
    reason: Mapped[str] = mapped_column(String(120))
    summary: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(40), default="open")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    # Auto-seed your dev store if provided in .env
    if settings.dev_shop_domain and settings.dev_shop_access_token:
        with SessionLocal() as db:
            existing = db.get(Shop, settings.dev_shop_domain)
            if not existing:
                db.add(
                    Shop(
                        shop_domain=settings.dev_shop_domain,
                        access_token=settings.dev_shop_access_token,
                    )
                )
                db.commit()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
