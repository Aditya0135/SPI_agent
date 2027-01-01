"""Local smoke test. Discovery is the default. --invoice records one investigation step."""

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

from fastmcp import Client
from fastmcp.client.transports import StdioTransport


def client_for_case(case_id: int) -> Client:
    if case_id <= 0:
        raise ValueError("Choose a positive case ID.")
    src = Path(__file__).resolve().parents[1]
    env = {k: v for k, v in os.environ.items() if k.startswith("POSTGRES_")}
    env["PYTHONPATH"] = str(src)
    transport = StdioTransport(
        command=sys.executable,
        args=["-m", "mcp_server.server", "--case-id", str(case_id)],
        cwd=str(src.parent),
        env=env,
        keep_alive=False,
    )
    return Client(transport)


async def inspect_case(case_id: int, invoice: bool):
    async with client_for_case(case_id) as client:
        for tool in await client.list_tools():
            print(tool.name)
        if invoice:
            result = await client.call_tool("get_invoice", {})
            print(json.dumps(result.structured_content, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--case-id", type=int, required=True)
    parser.add_argument("--invoice", action="store_true")
    args = parser.parse_args()
    asyncio.run(inspect_case(args.case_id, args.invoice))
