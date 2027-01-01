"""One trusted case per local server. All nine tools use the same transaction wrapper."""

from dataclasses import dataclass, field
from typing import Callable

from database.models import Case, Proposal, ToolLog
from fastmcp.exceptions import ToolError
from pydantic_core import to_jsonable_python
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

MAX_STEPS = 10
CREDIT_LIMIT = 50_000


@dataclass
class Investigation:
    db: Session
    case: Case
    step: int
    refs: list[str] = field(default_factory=list)

    def record(self, row, *fields: str) -> dict:
        """Expose only the named columns and issue a server-generated citation."""
        ref = f"{row.__tablename__}:{row.id}"
        self.refs.append(ref)
        return {"ref": ref, **{key: getattr(row, key) for key in fields}}

    def previous_refs(self) -> set[str]:
        results = self.db.scalars(
            select(ToolLog.result).where(ToolLog.case_id == self.case.id)
        )
        return {ref for result in results for ref in result.get("refs", [])}


def make_runner(engine: Engine, case_id: int):
    if case_id <= 0:
        raise ValueError("A positive case ID is required.")

    def run(
        name: str, arguments: dict, action: Callable[[Investigation], dict]
    ) -> dict:
        with Session(engine) as db, db.begin():
            # Serialize concurrent calls for the same case in PostgreSQL.
            case = db.scalar(select(Case).where(Case.id == case_id).with_for_update())
            if case is None:
                raise ToolError("Case unavailable.")

            latest = db.scalar(
                select(Proposal)
                .where(Proposal.case_id == case.id)
                .order_by(Proposal.attempt.desc())
                .limit(1)
            )
            rejected = latest is not None and latest.review_status == "rejected"
            if case.status not in {"open", "investigating"} and not (
                case.status == "review" and rejected
            ):
                raise ToolError("Case is not open for investigation.")
            if latest is not None and not rejected:
                raise ToolError("A proposal already exists for review or was approved.")
            if rejected and latest.attempt >= 2:
                case.status = "escalated"
                return {"status": "escalated", "reason": "Second rejection."}

            last = db.scalar(
                select(func.max(ToolLog.step)).where(ToolLog.case_id == case.id)
            )
            step = (last or 0) + 1
            if step > MAX_STEPS:
                case.status = "escalated"
                return {"status": "escalated", "reason": "No investigation steps left."}

            ctx = Investigation(db, case, step)
            case.status = "investigating"
            data = action(ctx)
            if step == MAX_STEPS and case.status == "investigating":
                case.status = "escalated"
                data["escalation_reason"] = "Step limit reached without a proposal."

            result = to_jsonable_python(
                {
                    "case_id": case.id,
                    "step": step,
                    "status": case.status,
                    "refs": ctx.refs,
                    "data": data,
                }
            )
            db.add(
                ToolLog(
                    case_id=case.id,
                    step=step,
                    tool_name=name,
                    arguments=arguments,
                    result=result,
                )
            )
            return result  # db.begin() commits before the caller receives the result.

    return run
