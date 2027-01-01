"""Delivery evidence, including split shipments and inspected returns."""

from database.models import OrderItem
from sqlalchemy import select
from sqlalchemy.orm import selectinload


def register(mcp, run):
    @mcp.tool
    def get_shipment() -> dict:
        """Get deliveries and damage per order line, plus return inspections for this invoice."""
        return run("get_shipment", {}, read_shipments)


def read_shipments(ctx):
    invoice = ctx.case.invoice
    lines = []
    if invoice.order_id is not None:
        rows = ctx.db.scalars(
            select(OrderItem)
            .where(OrderItem.order_id == invoice.order_id)
            .options(selectinload(OrderItem.shipments))
            .order_by(OrderItem.id)
        )
        for item in rows:
            lines.append(
                {
                    "item": ctx.record(item, "sku", "quantity"),
                    "shipments": [
                        ctx.record(
                            s,
                            "tracking_number",
                            "shipped_on",
                            "delivered_on",
                            "delivered_quantity",
                            "damaged_quantity",
                            "damage_notes",
                        )
                        for s in sorted(item.shipments, key=lambda x: x.id)
                    ],
                }
            )
    returns = [
        {
            "return": ctx.record(
                r,
                "return_number",
                "status",
                "reason",
                "received_at",
                "inspection_notes",
            ),
            "items": [
                ctx.record(
                    i,
                    "invoice_item_id",
                    "returned_quantity",
                    "accepted_quantity",
                    "rejected_quantity",
                    "inspection_notes",
                )
                for i in r.items
            ],
        }
        for r in invoice.returns
    ]
    return {
        "has_order": invoice.order_id is not None,
        "lines": lines,
        "returns": returns,
    }
