"""Financial evidence for this invoice, including prior credits and disputes."""

from database.models import Case, CaseClaim, PaymentAllocation
from sqlalchemy import select
from sqlalchemy.orm import selectinload


def register(mcp, run):
    @mcp.tool
    def get_payment_history() -> dict:
        """Get allocations, credits and dispute claims on this invoice. Claims are unverified."""
        return run("get_payment_history", {}, read_payments)


def read_payments(ctx):
    invoice = ctx.case.invoice
    allocations = ctx.db.scalars(
        select(PaymentAllocation)
        .where(
            PaymentAllocation.invoice_id == invoice.id,
            PaymentAllocation.customer_id == invoice.customer_id,
        )
        .options(selectinload(PaymentAllocation.payment))
        .order_by(PaymentAllocation.id)
    )
    claims = ctx.db.scalars(
        select(CaseClaim)
        .join(Case, Case.id == CaseClaim.case_id)
        .where(Case.invoice_id == invoice.id)
        .order_by(CaseClaim.id)
    )
    return {
        "allocations": [
            {
                "allocation": ctx.record(a, "allocated_cents", "allocated_at"),
                "payment": ctx.record(a.payment, "payment_reference", "received_at"),
                "current": a.payment_id == ctx.case.payment_id,
            }
            for a in allocations
        ],
        "credits": [
            ctx.record(c, "credit_number", "amount_cents", "reason", "issued_on")
            for c in invoice.credit_notes
        ],
        "claims": [
            ctx.record(c, "claim_type", "description", "claimed_cents", "status")
            for c in claims
        ],
        "remaining_case_shortfall_cents": ctx.case.missing_cents,
    }
