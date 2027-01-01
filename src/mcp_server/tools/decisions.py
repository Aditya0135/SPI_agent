"""Validate and save proposals. Human review happens outside MCP."""

from database.models import Proposal
from fastmcp.exceptions import ToolError
from sqlalchemy import select

from mcp_server.rules import CREDIT_LIMIT
from mcp_server.schemas import ProposalInput


def register(mcp, run):
    @mcp.tool
    def submit_decision(proposal: ProposalInput) -> dict:
        """Save a proposal for human review with exact record refs from earlier steps.
        Use escalate with zero amounts for missing evidence. No money or messages are sent.
        """
        return run(
            "submit_decision",
            {"proposal": proposal.model_dump(mode="json")},
            lambda ctx: save(ctx, proposal),
        )


def save(ctx, p):
    case = ctx.case
    decision, credit, balance = p.decision, p.credit_cents, p.balance_cents
    reason = p.reason.strip()
    if not reason:
        raise ToolError("Explain your recommendation.")
    refs = sorted(set(p.evidence))
    if not set(refs) <= ctx.previous_refs():
        raise ToolError(
            "Every reference must come from an earlier result for this case."
        )

    if credit > CREDIT_LIMIT:
        reason = (
            f"Requested credit of {credit} cents exceeds the review limit. {reason}"
        )
        decision, credit, balance = "escalate", 0, 0
    if decision == "escalate":
        if credit or balance:
            raise ToolError("Escalation requires two zero amounts.")
    else:
        if not refs:
            raise ToolError("Cite evidence or escalate.")
        if credit + balance != case.missing_cents:
            raise ToolError("Credit plus balance must equal the case shortfall.")
        expected = (
            "split" if credit and balance else "credit" if credit else "request_balance"
        )
        if decision != expected:
            raise ToolError("Decision and amounts disagree.")

    # The runner has locked the case and checked that a prior proposal was rejected.
    prior = ctx.db.scalar(select(Proposal.id).where(Proposal.case_id == case.id))
    row = Proposal(
        case_id=case.id,
        missing_cents=case.missing_cents,
        attempt=2 if prior else 1,
        decision=decision,
        credit_cents=credit,
        balance_cents=balance,
        reason=reason,
        evidence=[{"ref": ref} for ref in refs],
        review_status="pending",
    )
    ctx.db.add(row)
    ctx.db.flush()
    case.status = "escalated" if decision == "escalate" else "review"
    return {
        "proposal_id": row.id,
        "attempt": row.attempt,
        "decision": decision,
        "credit_cents": credit,
        "balance_cents": balance,
        "review_status": "pending",
    }
