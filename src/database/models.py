from datetime import date, datetime
from sqlalchemy import DateTime, BigInteger, CheckConstraint, ForeignKey, ForeignKeyConstraint, UniqueConstraint

from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
    relationship,
)
from typing import Annotated, Any

from sqlalchemy import func
from sqlalchemy.dialects.postgresql import JSONB
Cents = Annotated[
    int,
    mapped_column(BigInteger)
]

Timestamp = Annotated[
    datetime,
    mapped_column(DateTime(timezone=True))
]

class Base(DeclarativeBase):
    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True
    )

class Customer(Base):
    __tablename__ = "customers"

    customer_number: Mapped[str] = mapped_column(
        unique=True
    )
    name: Mapped[str]
    email: Mapped[str | None]

    invoices: Mapped[list["Invoice"]] = relationship(
        back_populates="customer"
    )

class Invoice(Base):
    __tablename__ = "invoices"

    __table_args__ = (
        CheckConstraint(
            "total_cents > 0",
            name="positive_total"
        ),
        CheckConstraint(
            "due_on >= issued_on",
            name="valid_invoice_dates"
        ),
        ForeignKeyConstraint(
            ["customer_id", "order_id"],
            ["orders.customer_id", "orders.id"]
        ),
        UniqueConstraint("customer_id", "id")
    )

    invoice_number: Mapped[str] = mapped_column(
        unique=True
    )

    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id"),
        index=True
    )

    order_id: Mapped[int | None] = mapped_column(
    BigInteger
    )

    order: Mapped["Order | None"] = relationship(
    foreign_keys=[order_id]
    )

    issued_on: Mapped[date]
    due_on: Mapped[date]

    total_cents: Mapped[int] = mapped_column(
        BigInteger
    )

    credit_notes: Mapped[list["CreditNote"]] = relationship(
    back_populates="invoice"
    )

    allocations: Mapped[list["PaymentAllocation"]] = relationship(
        back_populates="invoice",
        foreign_keys="PaymentAllocation.invoice_id"
    )

    returns: Mapped[list["ProductReturn"]] = relationship(
        back_populates="invoice"
    )

    pdf_path: Mapped[str | None]

    customer: Mapped[Customer] = relationship(
        back_populates="invoices"
    )
    items: Mapped[list["InvoiceItem"]] = relationship(
    back_populates="invoice"
    )


class InvoiceItem(Base):
    __tablename__ = "invoice_items"

    __table_args__ = (
        UniqueConstraint("invoice_id", "id"),
        CheckConstraint(
            "quantity > 0",
            name="invoice_quantity"
        ),
        CheckConstraint(
            "unit_price_cents >= 0",
            name="invoice_price"
        ),
    )

    invoice_id: Mapped[int] = mapped_column(
        ForeignKey("invoices.id"),
        index=True
    )

    sku: Mapped[str] = mapped_column(
    ForeignKey("inventory.sku"),
    index=True
    )

    inventory: Mapped["Inventory"] = relationship()

    quantity: Mapped[int]

    unit_price_cents: Mapped[int] = mapped_column(
        BigInteger
    )

    invoice: Mapped[Invoice] = relationship(
        back_populates="items"
    )

class Contract(Base):
    __tablename__ = "contracts"

    __table_args__ = (
        UniqueConstraint("customer_id", "id"),
        CheckConstraint(
            "discount_bps BETWEEN 0 AND 10000",
            name="discount_range"
        ),
        CheckConstraint(
            "payment_terms_days >= 0",
            name="payment_terms"
        ),
        CheckConstraint(
            "valid_until >= valid_from",
            name="date_order"
        ),
    )

    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id")
    )

    valid_from: Mapped[date]
    valid_until: Mapped[date | None]

    discount_bps: Mapped[int] = mapped_column(
        server_default="0"
    )

    payment_terms_days: Mapped[int]
    terms: Mapped[str | None]

    customer: Mapped[Customer] = relationship()

class Order(Base):
    __tablename__ = "orders"

    __table_args__ = (
        UniqueConstraint("customer_id", "id"),
        ForeignKeyConstraint(
            ["customer_id", "contract_id"],
            ["contracts.customer_id", "contracts.id"]
        ),
    )

    order_number: Mapped[str] = mapped_column(
        unique=True
    )

    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id")
    )

    contract_id: Mapped[int | None] = mapped_column(
        BigInteger
    )

    ordered_on: Mapped[date]

    customer: Mapped[Customer] = relationship()

    contract: Mapped[Contract | None] = relationship(
        foreign_keys=[contract_id]
    )

    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order"
    )

class OrderItem(Base):
    __tablename__ = "order_items"

    __table_args__ = (
        CheckConstraint(
            "quantity > 0",
            name="quantity"
        ),
        CheckConstraint(
            "unit_price_cents >= 0",
            name="unit_price"
        ),
    )

    order_id: Mapped[int] = mapped_column(
        ForeignKey("orders.id"),
        index=True
    )

    sku: Mapped[str] = mapped_column(
    ForeignKey("inventory.sku"),
    index=True
    )
    inventory: Mapped["Inventory"] = relationship()
    quantity: Mapped[int]

    unit_price_cents: Mapped[int] = mapped_column(
        BigInteger
    )

    order: Mapped[Order] = relationship(
        back_populates="items"
    )

    shipments: Mapped[list["Shipment"]] = relationship(
    back_populates="order_item"
)

class Shipment(Base):
    __tablename__ = "shipments"

    __table_args__ = (
        CheckConstraint(
            "delivered_quantity >= 0",
            name="delivered_nonnegative"
        ),
        CheckConstraint(
            "damaged_quantity BETWEEN 0 AND delivered_quantity",
            name="damage_range"
        ),
        CheckConstraint(
            "delivered_on >= shipped_on",
            name="shipment_dates"
        ),
        CheckConstraint(
            "delivered_on IS NOT NULL OR delivered_quantity = 0",
            name="delivery_date"
        ),
    )

    order_item_id: Mapped[int] = mapped_column(
        ForeignKey("order_items.id"),
        index=True
    )

    tracking_number: Mapped[str | None]

    shipped_on: Mapped[date]
    delivered_on: Mapped[date | None]

    delivered_quantity: Mapped[int] = mapped_column(
        server_default="0"
    )

    damaged_quantity: Mapped[int] = mapped_column(
        server_default="0"
    )

    damage_notes: Mapped[str | None]

    order_item: Mapped[OrderItem] = relationship(
        back_populates="shipments"
    )

class Inventory(Base):
    __tablename__ = "inventory"

    __table_args__ = (
        CheckConstraint(
            "on_hand >= 0",
            name="stock_nonnegative"
        ),
        CheckConstraint(
            "reserved BETWEEN 0 AND on_hand",
            name="valid_reservation"
        ),
    )

    sku: Mapped[str] = mapped_column(
        unique=True
    )

    product_name: Mapped[str]

    on_hand: Mapped[int] = mapped_column(
        server_default="0"
    )

    reserved: Mapped[int] = mapped_column(
        server_default="0"
    )

    @property
    def available(self) -> int:
        return self.on_hand - self.reserved

class Payment(Base):
    __tablename__ = "payments"

    __table_args__ = (
        UniqueConstraint("customer_id", "id"),

        CheckConstraint(
            "amount_cents > 0",
            name="positive_amount"
        ),
    )

    payment_reference: Mapped[str] = mapped_column(
        unique=True
    )

    customer_id: Mapped[int | None] = mapped_column(
        ForeignKey("customers.id")
    )

    # Optional remittance hint from the bank or customer. A transfer that pays
    # several invoices is represented authoritatively by PaymentAllocation rows.
    invoice_reference: Mapped[str | None]

    received_at: Mapped[Timestamp]

    amount_cents: Mapped[Cents]

    customer_note: Mapped[str | None]

    allocations: Mapped[list["PaymentAllocation"]] = relationship(
        back_populates="payment"
    )

class PaymentAllocation(Base):
    __tablename__ = "payment_allocations"

    # One row allocates part of a payment to one invoice. Multiple rows allow a
    # single bank transfer to cover multiple invoices. Short allocations can
    # create separate invoice-level Cases, each with its own missing cents.

    __table_args__ = (
        UniqueConstraint(
            "payment_id",
            "invoice_id"
        ),

        ForeignKeyConstraint(
            ["customer_id", "payment_id"],
            ["payments.customer_id", "payments.id"]
        ),

        ForeignKeyConstraint(
            ["customer_id", "invoice_id"],
            ["invoices.customer_id", "invoices.id"]
        ),

        CheckConstraint(
            "allocated_cents > 0",
            name="positive_allocation"
        ),
    )

    customer_id: Mapped[int] = mapped_column(
        BigInteger
    )

    payment_id: Mapped[int] = mapped_column(
        BigInteger
    )

    invoice_id: Mapped[int] = mapped_column(
        BigInteger,
        index=True
    )

    allocated_cents: Mapped[Cents]

    allocated_at: Mapped[Timestamp] = mapped_column(
        server_default=func.now()
    )

    allocation_method: Mapped[str]

    payment: Mapped[Payment] = relationship(
        back_populates="allocations"
    )

    invoice: Mapped[Invoice] = relationship(
        back_populates="allocations",
        foreign_keys=[invoice_id]
    )

class CreditNote(Base):
    __tablename__ = "credit_notes"

    __table_args__ = (
        CheckConstraint(
            "amount_cents > 0",
            name="positive_amount"
        ),
    )

    credit_number: Mapped[str] = mapped_column(
        unique=True
    )

    invoice_id: Mapped[int] = mapped_column(
        ForeignKey("invoices.id"),
        index=True
    )

    issued_on: Mapped[date]

    amount_cents: Mapped[int] = mapped_column(
        BigInteger
    )

    reason: Mapped[str]

    invoice: Mapped[Invoice] = relationship(
        back_populates="credit_notes"
    )

class Email(Base):
    __tablename__ = "emails"

    __table_args__ = (
        ForeignKeyConstraint(
            ["customer_id", "invoice_id"],
            ["invoices.customer_id", "invoices.id"]
        ),
    )

    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id"),
        index=True
    )

    invoice_id: Mapped[int | None] = mapped_column(
        BigInteger
    )

    sent_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True)
    )

    sender: Mapped[str]
    subject: Mapped[str]
    body: Mapped[str]

    customer: Mapped[Customer] = relationship()

    invoice: Mapped[Invoice | None] = relationship(
        foreign_keys=[invoice_id]
    )

class Case(Base):
    __tablename__ = "cases"

    # Cases are invoice-level investigations. A multi-invoice payment can have
    # multiple cases, one for each invoice allocation that leaves a shortfall.

    __table_args__ = (
        ForeignKeyConstraint(
            ["payment_id", "invoice_id"],
            [
                "payment_allocations.payment_id",
                "payment_allocations.invoice_id"
            ]
        ),

        UniqueConstraint("id", "missing_cents"),

        UniqueConstraint("id", "invoice_id"),

        CheckConstraint(
            "missing_cents > 0",
            name="positive_shortfall"
        ),

        CheckConstraint(
            "status IN ('open', 'investigating', "
            "'waiting', 'review', 'resolved', 'escalated')",
            name="status"
        ),
    )

    payment_id: Mapped[int] = mapped_column(
        BigInteger
    )

    invoice_id: Mapped[int] = mapped_column(
        ForeignKey("invoices.id"),
        index=True
    )

    missing_cents: Mapped[Cents]

    opened_at: Mapped[Timestamp] = mapped_column(
        server_default=func.now()
    )

    status: Mapped[str] = mapped_column(
        server_default="open"
    )

    invoice: Mapped[Invoice] = relationship()

    allocation: Mapped["PaymentAllocation"] = relationship(
        viewonly=True
    )

    claims: Mapped[list["CaseClaim"]] = relationship(
        back_populates="case"
    )

    tool_logs: Mapped[list["ToolLog"]] = relationship(
        back_populates="case"
    )

    proposals: Mapped[list["Proposal"]] = relationship(
        back_populates="case"
    )


class CaseClaim(Base):
    __tablename__ = "case_claims"
    __table_args__ = (
        ForeignKeyConstraint(["case_id", "invoice_id"], ["cases.id", "cases.invoice_id"]),
        ForeignKeyConstraint(
            ["invoice_id", "invoice_item_id"], ["invoice_items.invoice_id", "invoice_items.id"]
        ),
        CheckConstraint("claimed_cents > 0", name="positive_claim"),
        CheckConstraint(
            "verified_cents >= 0 AND verified_cents <= claimed_cents", name="verified_amount"
        ),
        CheckConstraint(
            "status IN ('pending','accepted','partial','rejected')", name="claim_status"
        ),
    )
    case_id: Mapped[int] = mapped_column(BigInteger, index=True)
    invoice_id: Mapped[int] = mapped_column(BigInteger)
    invoice_item_id: Mapped[int | None] = mapped_column(BigInteger)
    claim_type: Mapped[str]
    description: Mapped[str]
    claimed_cents: Mapped[Cents | None]
    verified_cents: Mapped[Cents | None]
    status: Mapped[str] = mapped_column(server_default="pending")
    evidence: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    created_at: Mapped[Timestamp] = mapped_column(server_default=func.now())
    case: Mapped[Case] = relationship(back_populates="claims")
    invoice_item: Mapped[InvoiceItem | None] = relationship(foreign_keys=[invoice_item_id])


class ProductReturn(Base):
    __tablename__ = "returns"
    __table_args__ = (
        UniqueConstraint("id", "invoice_id"),
        CheckConstraint("received_at >= requested_at", name="return_dates"),
        CheckConstraint(
            "status IN ('requested','authorized','received','inspected','rejected')",
            name="return_status",
        ),
    )
    return_number: Mapped[str] = mapped_column(unique=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id"), index=True)
    requested_at: Mapped[Timestamp] = mapped_column(server_default=func.now())
    received_at: Mapped[Timestamp | None]
    reason: Mapped[str]
    status: Mapped[str] = mapped_column(server_default="requested")
    inspection_notes: Mapped[str | None]
    invoice: Mapped[Invoice] = relationship(back_populates="returns")
    items: Mapped[list["ReturnItem"]] = relationship(back_populates="product_return")


class ReturnItem(Base):
    __tablename__ = "return_items"
    __table_args__ = (
        UniqueConstraint("return_id", "invoice_item_id"),
        ForeignKeyConstraint(["return_id", "invoice_id"], ["returns.id", "returns.invoice_id"]),
        ForeignKeyConstraint(
            ["invoice_id", "invoice_item_id"], ["invoice_items.invoice_id", "invoice_items.id"]
        ),
        CheckConstraint("returned_quantity > 0", name="positive_return_quantity"),
        CheckConstraint(
            "accepted_quantity >= 0 AND rejected_quantity >= 0", name="nonnegative_inspection"
        ),
        CheckConstraint(
            "accepted_quantity + rejected_quantity <= returned_quantity",
            name="valid_inspection_quantity",
        ),
    )
    return_id: Mapped[int] = mapped_column(BigInteger)
    invoice_id: Mapped[int] = mapped_column(BigInteger)
    invoice_item_id: Mapped[int] = mapped_column(BigInteger, index=True)
    returned_quantity: Mapped[int]
    accepted_quantity: Mapped[int] = mapped_column(server_default="0")
    rejected_quantity: Mapped[int] = mapped_column(server_default="0")
    condition: Mapped[str | None]
    inspection_notes: Mapped[str | None]
    product_return: Mapped[ProductReturn] = relationship(back_populates="items")
    invoice_item: Mapped[InvoiceItem] = relationship(foreign_keys=[invoice_item_id])


class ToolLog(Base):
    __tablename__ = "tool_logs"

    __table_args__ = (
        UniqueConstraint("case_id", "step"),
        CheckConstraint(
            "step BETWEEN 1 AND 10",
            name="step_limit"
        ),
    )

    case_id: Mapped[int] = mapped_column(
        ForeignKey("cases.id")
    )

    step: Mapped[int]

    tool_name: Mapped[str]

    arguments: Mapped[dict[str, Any]] = mapped_column(
        JSONB
    )

    result: Mapped[dict[str, Any]] = mapped_column(
        JSONB
    )

    called_at: Mapped[Timestamp] = mapped_column(
        server_default=func.now()
    )

    case: Mapped[Case] = relationship(
        back_populates="tool_logs"
    )

class Proposal(Base):
    __tablename__ = "proposals"

    __table_args__ = (
        ForeignKeyConstraint(
            ["case_id", "missing_cents"],
            ["cases.id", "cases.missing_cents"]
        ),

        UniqueConstraint("case_id", "attempt"),

        CheckConstraint(
            "attempt IN (1, 2)",
            name="one_correction"
        ),

        CheckConstraint(
            "credit_cents BETWEEN 0 AND 50000 "
            "AND balance_cents >= 0",
            name="amounts"
        ),

        CheckConstraint(
            "(decision = 'escalate' "
            "AND credit_cents = 0 "
            "AND balance_cents = 0) OR "
            "(credit_cents + balance_cents = missing_cents "
            "AND ("
            "(decision = 'credit' AND balance_cents = 0) OR "
            "(decision = 'request_balance' AND credit_cents = 0) OR "
            "(decision = 'split' AND credit_cents > 0 "
            "AND balance_cents > 0)))",
            name="decision_amounts"
        ),

        CheckConstraint(
            "(review_status = 'pending' "
            "AND reviewed_at IS NULL AND reviewer IS NULL) OR "
            "(review_status IN ('approved', 'rejected') "
            "AND reviewed_at IS NOT NULL "
            "AND reviewer IS NOT NULL)",
            name="review"
        ),
    )

    case_id: Mapped[int] = mapped_column(BigInteger)

    missing_cents: Mapped[Cents]

    attempt: Mapped[int] = mapped_column(
        server_default="1"
    )

    decision: Mapped[str]

    credit_cents: Mapped[Cents]

    balance_cents: Mapped[Cents]

    reason: Mapped[str]

    evidence: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB
    )

    created_at: Mapped[Timestamp] = mapped_column(
        server_default=func.now()
    )

    review_status: Mapped[str] = mapped_column(
        server_default="pending"
    )

    reviewed_at: Mapped[Timestamp | None]

    reviewer: Mapped[str | None]

    case: Mapped[Case] = relationship(
        back_populates="proposals"
    )

