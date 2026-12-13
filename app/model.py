from datetime import datetime, timezone
from sqlalchemy import  String, Integer, DateTime, ForeignKey, CheckConstraint, UniqueConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


#______________________________________ ACCOUNT MODEL_________________________________________________________
class Account(Base):
    __tablename__ = "accounts"

    __table_args__ = (
        CheckConstraint(
            "type IN ('project', 'buyer', 'system')",
            name="check_account_type"
        ),
    )

    id: Mapped[str] = mapped_column(
        String(100),
        primary_key=True
    )

    name: Mapped[str] = mapped_column(
        String(200),
        nullable=False
    )

    type: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )


#___________________________________BATCH MODEL________________________________________________
class Batch(Base):
    __tablename__ = "batches"

    __table_args__ = (
        CheckConstraint(
            "quantity_issued > 0",
            name="check_batch_quantity"
        ),
    )

    id: Mapped[str] = mapped_column(
        String(100),
        primary_key=True
    )

    project_account_id: Mapped[str] = mapped_column(
        String(100),
        ForeignKey("accounts.id"),
        nullable=False
    )

    vintage: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    quantity_issued: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )


#_____________________________________________TRANSACTION MODEL__________________________________________________
class Transaction(Base):
    __tablename__ = "transactions"

    __table_args__ = (
        CheckConstraint(
            "type IN ('issue', 'transfer', 'retire')",
            name="check_transaction_type"
        ),
        CheckConstraint(
            "quantity BETWEEN 1 AND 1000000",
            name="check_transaction_quantity"
        ),
        UniqueConstraint(
            "idempotency_key",
            name="unique_idempotency_key"
        ),
        Index(
            "idx_transaction_created_at",
            "created_at",
            "id"
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True
    )

    type: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    batch_id: Mapped[str] = mapped_column(
        String(100),
        ForeignKey("batches.id"),
        nullable=False
    )

    from_account_id: Mapped[str] = mapped_column(
        String(100),
        ForeignKey("accounts.id"),
        nullable=False
    )

    to_account_id: Mapped[str] = mapped_column(
        String(100),
        ForeignKey("accounts.id"),
        nullable=False
    )

    quantity: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    beneficiary: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True
    )

    idempotency_key: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    request_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    prev_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False
    )

    hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False
    )


#_______________________________________ENTRY MODEL________________________________________________-
class Entry(Base):
    __tablename__ = "entries"

    __table_args__ = (
        CheckConstraint(
            "delta != 0",
            name="check_entry_delta"
        ),
        Index(
            "idx_entry_account_batch",
            "account_id",
            "batch_id"
        ),
    )

    transaction_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("transactions.id"),
        primary_key=True
    )

    account_id: Mapped[str] = mapped_column(
        String(100),
        ForeignKey("accounts.id"),
        primary_key=True
    )

    batch_id: Mapped[str] = mapped_column(
        String(100),
        ForeignKey("batches.id"),
        primary_key=True
    )

    delta: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )
