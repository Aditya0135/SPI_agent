from datetime import date
from sys import argv

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.database.connection import get_engine
from src.database.models import Customer, Invoice

engine = get_engine()

query = select(Invoice).where(
    Invoice.invoice_number == "DEMO-INV-001"
)

if argv[1:] == ["insert"]:
    with Session(engine) as session, session.begin():

        if session.scalar(query) is None:

            customer = Customer(
                customer_number="DEMO-C001",
                name="Demo Electronics"
            )

            invoice = Invoice(
                invoice_number="DEMO-INV-001",
                customer=customer,
                issued_on=date(2026, 12, 27),
                due_on=date(2027, 1, 26),
                total_cents=200_000
            )

            session.add(invoice)

            session.flush()

elif argv[1:] != ["verify"]:
    raise SystemExit("Use insert or verify")

with Session(engine) as session:

    invoice = session.scalars(query).one()

    assert invoice.customer.customer_number == "DEMO-C001"
    assert invoice.customer.name == "Demo Electronics"
    assert invoice.total_cents == 200_000

    print("Invoice ID:", invoice.id)
    print("Invoice:", invoice.invoice_number)
    print("Customer ID:", invoice.customer.id)
    print("Customer:", invoice.customer.name)
    print("Amount in cents:", invoice.total_cents)