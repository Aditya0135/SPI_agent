"""Fixed arithmetic operations on integers. No user-supplied expressions."""

from fastmcp.exceptions import ToolError

from mcp_server.schemas import Operation


def compute(operation: Operation, amount_cents: int, operand: int) -> int:
    if amount_cents < 0 or operand < 0:
        raise ToolError("Inputs must be nonnegative.")
    if operation == "add":
        return amount_cents + operand
    if operation == "subtract":
        return amount_cents - operand
    if operation == "multiply":
        return amount_cents * operand
    if operation == "discount_bps" and operand <= 10_000:
        # Round a nonnegative discount to the nearest cent, ties up.
        return (amount_cents * operand + 5_000) // 10_000
    raise ToolError("Use a supported operation and a discount from 0 to 10000 bps.")


def register(mcp, run):
    @mcp.tool
    def calculate(operation: Operation, amount_cents: int, operand: int) -> dict:
        """Add/subtract cents, multiply by quantity, or compute a discount amount.
        For discount_bps use 500 for 5 percent. Half cents round up.
        """
        args = {
            "operation": operation,
            "amount_cents": amount_cents,
            "operand": operand,
        }
        return run("calculate", args, lambda ctx: {"result_cents": compute(**args)})
