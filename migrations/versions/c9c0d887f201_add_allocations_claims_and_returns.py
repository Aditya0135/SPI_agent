"""Add payment allocations case claims and product returns

Revision ID: c9c0d887f201
Revises: a4df8151f77b
Create Date: 2026-12-29 09:56:04.090116

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "c9c0d887f201"
down_revision: Union[str, Sequence[str], None] = "a4df8151f77b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Parent keys must exist before creating the four dependent tables.
    op.add_column("payments", sa.Column("customer_id", sa.BigInteger(), nullable=True))
    op.create_foreign_key("fk_payments_customer", "payments", "customers", ["customer_id"], ["id"])
    op.create_unique_constraint("uq_payments_customer_id_id", "payments", ["customer_id", "id"])
    op.create_unique_constraint("uq_cases_id_invoice_id", "cases", ["id", "invoice_id"])
    op.create_unique_constraint(
        "uq_invoice_items_invoice_id_id", "invoice_items", ["invoice_id", "id"]
    )
    op.create_table(
        "payment_allocations",
        sa.Column("customer_id", sa.BigInteger(), nullable=False),
        sa.Column("payment_id", sa.BigInteger(), nullable=False),
        sa.Column("invoice_id", sa.BigInteger(), nullable=False),
        sa.Column("allocated_cents", sa.BigInteger(), nullable=False),
        sa.Column(
            "allocated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("allocation_method", sa.String(), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.CheckConstraint("allocated_cents > 0", name="positive_allocation"),
        sa.ForeignKeyConstraint(
            ["customer_id", "invoice_id"],
            ["invoices.customer_id", "invoices.id"],
        ),
        sa.ForeignKeyConstraint(
            ["customer_id", "payment_id"],
            ["payments.customer_id", "payments.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("payment_id", "invoice_id"),
    )
    op.create_index(
        op.f("ix_payment_allocations_invoice_id"),
        "payment_allocations",
        ["invoice_id"],
        unique=False,
    )
    op.create_table(
        "returns",
        sa.Column("return_number", sa.String(), nullable=False),
        sa.Column("invoice_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "requested_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reason", sa.String(), nullable=False),
        sa.Column("status", sa.String(), server_default="requested", nullable=False),
        sa.Column("inspection_notes", sa.String(), nullable=True),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.CheckConstraint(
            "status IN ('requested','authorized','received','inspected','rejected')",
            name="return_status",
        ),
        sa.CheckConstraint("received_at >= requested_at", name="return_dates"),
        sa.ForeignKeyConstraint(
            ["invoice_id"],
            ["invoices.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "invoice_id"),
        sa.UniqueConstraint("return_number"),
    )
    op.create_index(op.f("ix_returns_invoice_id"), "returns", ["invoice_id"], unique=False)
    op.create_table(
        "return_items",
        sa.Column("return_id", sa.BigInteger(), nullable=False),
        sa.Column("invoice_id", sa.BigInteger(), nullable=False),
        sa.Column("invoice_item_id", sa.BigInteger(), nullable=False),
        sa.Column("returned_quantity", sa.Integer(), nullable=False),
        sa.Column("accepted_quantity", sa.Integer(), server_default="0", nullable=False),
        sa.Column("rejected_quantity", sa.Integer(), server_default="0", nullable=False),
        sa.Column("condition", sa.String(), nullable=True),
        sa.Column("inspection_notes", sa.String(), nullable=True),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.CheckConstraint(
            "accepted_quantity + rejected_quantity <= returned_quantity",
            name="valid_inspection_quantity",
        ),
        sa.CheckConstraint(
            "accepted_quantity >= 0 AND rejected_quantity >= 0", name="nonnegative_inspection"
        ),
        sa.CheckConstraint("returned_quantity > 0", name="positive_return_quantity"),
        sa.ForeignKeyConstraint(
            ["invoice_id", "invoice_item_id"],
            ["invoice_items.invoice_id", "invoice_items.id"],
        ),
        sa.ForeignKeyConstraint(
            ["return_id", "invoice_id"],
            ["returns.id", "returns.invoice_id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("return_id", "invoice_item_id"),
    )
    op.create_index(
        op.f("ix_return_items_invoice_item_id"), "return_items", ["invoice_item_id"], unique=False
    )
    op.create_table(
        "case_claims",
        sa.Column("case_id", sa.BigInteger(), nullable=False),
        sa.Column("invoice_id", sa.BigInteger(), nullable=False),
        sa.Column("invoice_item_id", sa.BigInteger(), nullable=True),
        sa.Column("claim_type", sa.String(), nullable=False),
        sa.Column("description", sa.String(), nullable=False),
        sa.Column("claimed_cents", sa.BigInteger(), nullable=True),
        sa.Column("verified_cents", sa.BigInteger(), nullable=True),
        sa.Column("status", sa.String(), server_default="pending", nullable=False),
        sa.Column("evidence", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.CheckConstraint(
            "status IN ('pending','accepted','partial','rejected')", name="claim_status"
        ),
        sa.CheckConstraint("claimed_cents > 0", name="positive_claim"),
        sa.CheckConstraint(
            "verified_cents >= 0 AND verified_cents <= claimed_cents", name="verified_amount"
        ),
        sa.ForeignKeyConstraint(
            ["case_id", "invoice_id"],
            ["cases.id", "cases.invoice_id"],
        ),
        sa.ForeignKeyConstraint(
            ["invoice_id", "invoice_item_id"],
            ["invoice_items.invoice_id", "invoice_items.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_case_claims_case_id"), "case_claims", ["case_id"], unique=False)

    # Each matched payment previously belonged to exactly one invoice.
    op.execute("""
        UPDATE payments AS p SET customer_id = i.customer_id
        FROM invoices AS i WHERE i.id = p.invoice_id
    """)
    op.execute("""
        INSERT INTO payment_allocations
            (customer_id, payment_id, invoice_id, allocated_cents, allocation_method)
        SELECT customer_id, id, invoice_id, amount_cents, 'legacy'
        FROM payments WHERE invoice_id IS NOT NULL
    """)
    op.create_foreign_key(
        "fk_cases_allocation",
        "cases",
        "payment_allocations",
        ["payment_id", "invoice_id"],
        ["payment_id", "invoice_id"],
    )
    op.drop_constraint("cases_payment_id_invoice_id_fkey", "cases", type_="foreignkey")
    op.drop_constraint("cases_payment_id_key", "cases", type_="unique")
    op.drop_index("ix_payments_invoice_id", table_name="payments")
    op.drop_constraint("payments_id_invoice_id_key", "payments", type_="unique")
    op.drop_constraint("payments_invoice_id_fkey", "payments", type_="foreignkey")
    op.drop_column("payments", "invoice_id")


def downgrade() -> None:
    # Refuse to discard data that cannot be represented in the original schema.
    op.execute("""
        DO $guard$
        BEGIN
            IF EXISTS (SELECT FROM case_claims) OR EXISTS (SELECT FROM returns)
               OR EXISTS (SELECT FROM payment_allocations a JOIN payments p ON p.id=a.payment_id
                          WHERE a.allocation_method <> 'legacy' OR a.allocated_cents <> p.amount_cents)
               OR EXISTS (SELECT FROM payments p WHERE customer_id IS NOT NULL
                          AND NOT EXISTS (SELECT FROM payment_allocations a WHERE a.payment_id=p.id))
               OR EXISTS (SELECT FROM payment_allocations GROUP BY payment_id HAVING count(*) > 1)
               OR EXISTS (SELECT FROM cases GROUP BY payment_id HAVING count(*) > 1)
            THEN
                RAISE EXCEPTION 'Cannot downgrade without losing data. Review allocations, cases and returns.';
            END IF;
        END;
        $guard$
    """)
    op.add_column("payments", sa.Column("invoice_id", sa.BigInteger(), nullable=True))
    op.execute("""
        UPDATE payments p SET invoice_id=a.invoice_id
        FROM payment_allocations a WHERE a.payment_id=p.id
    """)
    op.create_index("ix_payments_invoice_id", "payments", ["invoice_id"])
    op.create_foreign_key(
        "payments_invoice_id_fkey", "payments", "invoices", ["invoice_id"], ["id"]
    )
    op.create_unique_constraint("payments_id_invoice_id_key", "payments", ["id", "invoice_id"])
    op.create_unique_constraint("cases_payment_id_key", "cases", ["payment_id"])
    op.create_foreign_key(
        "cases_payment_id_invoice_id_fkey",
        "cases",
        "payments",
        ["payment_id", "invoice_id"],
        ["id", "invoice_id"],
    )
    op.drop_constraint("fk_cases_allocation", "cases", type_="foreignkey")
    for table in ("case_claims", "return_items", "returns", "payment_allocations"):
        op.drop_table(table)
    op.drop_constraint("uq_cases_id_invoice_id", "cases", type_="unique")
    op.drop_constraint("uq_invoice_items_invoice_id_id", "invoice_items", type_="unique")
    op.drop_constraint("uq_payments_customer_id_id", "payments", type_="unique")
    op.drop_constraint("fk_payments_customer", "payments", type_="foreignkey")
    op.drop_column("payments", "customer_id")
