"""Local SPI server. The trusted launcher selects the case before discovery."""

import argparse

from database.connection import get_engine
from fastmcp import FastMCP
from sqlalchemy import Engine

from mcp_server.rules import make_runner
from mcp_server.tools import (
    calculator,
    communication,
    contracts,
    decisions,
    invoices,
    orders,
    payments,
    shipments,
)


def build_server(engine: Engine, case_id: int) -> FastMCP:
    server = FastMCP("SPI investigations", mask_error_details=True)
    run = make_runner(engine, case_id)
    for module in (
        invoices,
        orders,
        shipments,
        calculator,
        payments,
        contracts,
        communication,
        decisions,
    ):
        module.register(server, run)
    return server


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--case-id", type=int, required=True)
    args = parser.parse_args()
    engine = get_engine()
    try:
        build_server(engine, args.case_id).run(transport="stdio")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
