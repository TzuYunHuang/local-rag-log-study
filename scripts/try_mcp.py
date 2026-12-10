"""Check the MCP server the way a client does: start it over stdio, list its tools, call both.

    python scripts/try_mcp.py            # uses logs/test/test_01_alu_dec.log
    python scripts/try_mcp.py logs/test/test_05_*.log
"""
import asyncio
import json
import pathlib
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = pathlib.Path(__file__).resolve().parent.parent


def data(result):
    """Tool result -> Python object: structured content if the server sent it, else the JSON text."""
    out = result.structuredContent
    if out is None:
        out = json.loads("".join(c.text for c in result.content if c.type == "text"))
    return out.get("result", out) if isinstance(out, dict) and set(out) == {"result"} else out


async def main(log_path, server=ROOT / "scripts/mcp_server.py"):
    params = StdioServerParameters(command=sys.executable, args=[str(server)])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            print("tools:", [t.name for t in (await session.list_tools()).tools])

            log = pathlib.Path(log_path).read_text(encoding="utf-8")
            parsed = data(await session.call_tool("parse_log", {"log": log}))
            print("\nparse_log -> query:", parsed["query"])

            hits = data(await session.call_tool("search_cases", {"query": parsed["query"], "k": 3}))
            print("\nsearch_cases ->")
            for h in hits:
                print(f"  {h['score']:.3f}  {h['case_id']}  {h['root_cause']:18} {h['team_fix']}")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else ROOT / "logs/test/test_01_alu_dec.log"))
