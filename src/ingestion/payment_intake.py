import re
from collections import defaultdict
from collections.abc import Callable
from datetime import timezone
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from database.models import Case, CaseClaim, CreditNote, Invoice, Payment, PaymentAllocation

Cents = Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]
Reference = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class PaymentNeedsReview(ValueError):
    """The payment needs a person to confirm its allocation."""


class PaymentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    payment_reference: Reference
    amount_cents: Cents
    received_at: AwareDatetime
    customer_id: int | None = None
    invoice_reference: Reference | None = None
    customer_note: str | None = None


class InvoiceHint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    invoice_number: Reference
    allocated_cents: Cents | None = None


class StatedClaim(BaseModel):
    model_config = ConfigDict(extra="forbid")

    invoice_number: Reference
    description: Reference
    claimed_cents: Cents | None = None


class Remittance(BaseModel):
    model_config = ConfigDict(extra="forbid")

    invoices: list[InvoiceHint] = Field(default_factory=list)
    claims: list[StatedClaim] = Field(default_factory=list)


class AllocationPlan(BaseModel):
    invoice_id: int
    invoice_number: str
    allocated_cents: int
    missing_cents: int
    claims: list[StatedClaim]


class IntakeResult(BaseModel):
    payment_id: int
    status: Literal["processed", "already_processed"]
    allocations: list[AllocationPlan] = Field(default_factory=list)
    case_ids: list[int] = Field(default_factory=list)


Extractor = Callable[[str | None], Remittance]
ALLOCATION = re.compile(r"(?P<invoice>[^:\s]+):\s*(?P<amount>[0-9]+) cents", re.I)
CLAIM = re.compile(
    r"(?P<invoice>[^:\s]+):\s*(?P<reason>.+?)\s+Claim:\s*(?P<amount>[0-9]+) cents\.",
    re.I,
)


def extract_synthetic_remittance(note: str | None) -> Remittance:
    """Read the exact remittance format written by the synthetic generator."""
    invoices = []
    claims = []
    for line in (note or "").splitlines():
        line = line.strip()
        if not line:
            continue
        if allocation := ALLOCATION.fullmatch(line):
            invoices.append(InvoiceHint(
                invoice_number=allocation["invoice"],
                allocated_cents=int(allocation["amount"]),
            ))
        elif claim := CLAIM.fullmatch(line):
            claims.append(StatedClaim(
                invoice_number=claim["invoice"],
                description=claim["reason"],
                claimed_cents=int(claim["amount"]),
            ))
        else:
            raise PaymentNeedsReview("Remittance contains an unrecognized line.")
    return Remittance(invoices=invoices, claims=claims)


def plan_payment(
    session: Session,
    raw: PaymentInput,
    *,
    extractor: Extractor = extract_synthetic_remittance,
    lock_invoices: bool = False,
    replay_payment_id: int | None = None,
) -> list[AllocationPlan]:
    """Calculate allocations using invoice facts and the remittance."""
    if raw.customer_id is None:
        raise PaymentNeedsReview("Confirm the payer's customer ID.")

    remittance = extractor(raw.customer_note)
    amounts = {hint.invoice_number: hint.allocated_cents for hint in remittance.invoices}
    if len(amounts) != len(remittance.invoices):
        raise PaymentNeedsReview("Remittance lists an invoice more than once.")

    if raw.invoice_reference:
        if amounts and raw.invoice_reference not in amounts:
            raise PaymentNeedsReview("Bank invoice reference conflicts with remittance.")
        if not amounts:
            amounts[raw.invoice_reference] = None

    if not amounts:
        raise PaymentNeedsReview("No invoice reference was provided.")
    if len(amounts) == 1 and None in amounts.values():
        amounts = dict.fromkeys(amounts, raw.amount_cents)
    if any(amount is None for amount in amounts.values()):
        raise PaymentNeedsReview("A multi-invoice transfer needs an amount for each invoice.")
    allocated = {number: amount for number, amount in amounts.items() if amount is not None}
    if sum(allocated.values()) != raw.amount_cents:
        raise PaymentNeedsReview("Remittance allocations differ from the bank total.")

    claims_by_invoice = defaultdict(list)
    for claim in remittance.claims:
        if claim.invoice_number not in allocated:
            raise PaymentNeedsReview("A claim refers to an invoice outside this transfer.")
        claims_by_invoice[claim.invoice_number].append(claim)

    received_on = raw.received_at.astimezone(timezone.utc).date()
    invoice_query = (
        select(Invoice)
        .where(
            Invoice.customer_id == raw.customer_id,
            Invoice.invoice_number.in_(allocated),
            Invoice.issued_on <= received_on,
        )
        .order_by(Invoice.id)
    )
    if lock_invoices:
        invoice_query = invoice_query.with_for_update()
    invoices = session.scalars(invoice_query).all()
    if len(invoices) != len(allocated):
        raise PaymentNeedsReview("An invoice was missing, issued later, or outside this customer.")

    invoice_ids = [invoice.id for invoice in invoices]
    prior_query = select(
        PaymentAllocation.invoice_id, PaymentAllocation.allocated_at,
        PaymentAllocation.allocated_cents,
    ).where(PaymentAllocation.invoice_id.in_(invoice_ids))
    if replay_payment_id is not None:
        prior_query = prior_query.where(
            PaymentAllocation.payment_id != replay_payment_id,
            PaymentAllocation.allocated_at <= raw.received_at,
        )

    prior_paid = defaultdict(int)
    for invoice_id, allocated_at, cents in session.execute(prior_query):
        if allocated_at > raw.received_at:
            raise PaymentNeedsReview("This invoice already has a later payment allocation.")
        prior_paid[invoice_id] += cents

    credit_query = (
        select(CreditNote.invoice_id, func.sum(CreditNote.amount_cents))
        .where(CreditNote.invoice_id.in_(invoice_ids), CreditNote.issued_on <= received_on)
        .group_by(CreditNote.invoice_id)
    )
    posted_credits = dict(session.execute(credit_query).tuples().all())

    plan = []
    for invoice in invoices:
        cents = allocated[invoice.invoice_number]
        missing = invoice.total_cents - prior_paid[invoice.id] - posted_credits.get(invoice.id, 0)
        missing -= cents
        if missing < 0:
            raise PaymentNeedsReview(f"Payment exceeds the balance on {invoice.invoice_number}.")
        plan.append(AllocationPlan(
            invoice_id=invoice.id,
            invoice_number=invoice.invoice_number,
            allocated_cents=cents,
            missing_cents=missing,
            claims=claims_by_invoice[invoice.invoice_number],
        ))
    return plan


def ingest_payment(
    session: Session,
    raw: PaymentInput,
    *,
    extractor: Extractor = extract_synthetic_remittance,
) -> IntakeResult:
    """Write one transfer atomically. The caller commits the outer transaction."""
    with session.begin_nested():
        fields = raw.model_dump()
        session.execute(
            insert(Payment)
            .values(**fields)
            .on_conflict_do_nothing(index_elements=[Payment.payment_reference])
        )
        payment = session.scalars(
            select(Payment)
            .where(Payment.payment_reference == raw.payment_reference)
            .with_for_update()
        ).one()
        if any(getattr(payment, name) != value for name, value in fields.items()):
            raise PaymentNeedsReview("This payment reference already has different data.")

        if session.scalar(
            select(PaymentAllocation.id)
            .where(PaymentAllocation.payment_id == payment.id)
            .limit(1)
        ) is not None:
            return IntakeResult(payment_id=payment.id, status="already_processed")

        plan = plan_payment(session, raw, extractor=extractor, lock_invoices=True)
        session.add_all(
            PaymentAllocation(
                payment_id=payment.id,
                customer_id=payment.customer_id,
                invoice_id=item.invoice_id,
                allocated_cents=item.allocated_cents,
                allocated_at=payment.received_at,
                allocation_method="remittance",
            )
            for item in plan
        )
        session.flush()

        cases = []
        for item in plan:
            if item.missing_cents == 0:
                continue
            case = Case(
                payment_id=payment.id,
                invoice_id=item.invoice_id,
                missing_cents=item.missing_cents,
                opened_at=payment.received_at,
                status="open",
            )
            session.add(case)
            session.add_all(
                CaseClaim(
                    case=case,
                    invoice_id=item.invoice_id,
                    claim_type="remittance",
                    description=claim.description,
                    claimed_cents=claim.claimed_cents,
                    status="pending",
                    created_at=payment.received_at,
                )
                for claim in item.claims
            )
            cases.append(case)

        session.flush()
        return IntakeResult(
            payment_id=payment.id,
            status="processed",
            allocations=plan,
            case_ids=[case.id for case in cases],
        )
