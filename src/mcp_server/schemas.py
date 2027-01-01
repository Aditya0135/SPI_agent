"""Types exposed in the MCP tool descriptions."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Operation = Literal["add", "subtract", "multiply", "discount_bps"]
Decision = Literal["credit", "request_balance", "split", "escalate"]


class ProposalInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    decision: Decision
    credit_cents: int = Field(ge=0, le=2**63 - 1)
    balance_cents: int = Field(ge=0, le=2**63 - 1)
    reason: str = Field(min_length=1, max_length=1500)
    evidence: list[str] = Field(
        max_length=100,
        description="Copy exact ref values from this case's results, e.g. invoices:1024.",
    )
