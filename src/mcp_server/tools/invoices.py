"""Invoice header and line items."""


def register(mcp, run):
    @mcp.tool
    def get_invoice() -> dict:
        """Get the active case's invoice, prices, quantities, dates and shortfall in cents."""
        return run("get_invoice", {}, read_invoice)


def read_invoice(ctx):
    invoice = ctx.case.invoice
    return {
        "invoice": ctx.record(
            invoice, "invoice_number", "issued_on", "due_on", "total_cents"
        ),
        "missing_cents": ctx.case.missing_cents,
        "items": [
            ctx.record(line, "sku", "quantity", "unit_price_cents")
            for line in sorted(invoice.items, key=lambda x: x.id)
        ],
    }
