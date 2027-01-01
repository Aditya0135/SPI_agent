"""The order linked to the active invoice."""


def register(mcp, run):
    @mcp.tool
    def get_customer_order() -> dict:
        """Get agreed quantities and prices for the invoice's order. Match lines by SKU."""
        return run("get_customer_order", {}, read_order)


def read_order(ctx):
    order = ctx.case.invoice.order
    if order is None:
        return {"order": None, "items": [], "message": "No linked order."}
    return {
        "order": ctx.record(order, "order_number", "ordered_on"),
        "items": [
            ctx.record(item, "sku", "quantity", "unit_price_cents")
            for item in sorted(order.items, key=lambda x: x.id)
        ],
    }
