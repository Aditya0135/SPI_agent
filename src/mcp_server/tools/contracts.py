"""Return the exact agreement linked to the order, even when expired."""


def register(mcp, run):
    @mcp.tool
    def get_contract() -> dict:
        """Get order terms, validity dates and discount in basis points. 100 bps equals 1%."""
        return run("get_contract", {}, read_contract)


def read_contract(ctx):
    invoice = ctx.case.invoice
    order = invoice.order
    contract = order.contract if order else None
    if contract is None or contract.customer_id != invoice.customer_id:
        return {"contract": None, "message": "No matching linked contract."}
    return {
        "order": ctx.record(order, "ordered_on"),
        "contract": ctx.record(
            contract,
            "valid_from",
            "valid_until",
            "discount_bps",
            "payment_terms_days",
            "terms",
        ),
    }
