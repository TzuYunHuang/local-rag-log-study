"""MCP server exposing the two diagnosis tools to any MCP client (Claude Code, Claude Desktop).

It serves the same functions as the FastAPI agent (scripts/tools.py), so a client sees exactly
what the local pipeline uses. Here the *client's* model decides when to call them.

Transport is stdio: stdout carries the protocol, so never print() to stdout in this process.
Started by the client, not by hand:  python scripts/mcp_server.py
"""
from typing import Any

from mcp.server.fastmcp import FastMCP

import tools

mcp = FastMCP("rag-log")


@mcp.tool()
def parse_log(log: str) -> dict[str, Any]:
    """Parse a raw Verilator lint log into structured events.

    Returns {"events": [...], "query": "..."}. The query is built from the actionable warnings
    (harmless noise such as UNUSEDSIGNAL is dropped); pass it to search_cases.
    """
    return tools.parse_log(log)


@mcp.tool()
def search_cases(query: str, k: int = 3) -> list[dict[str, Any]]:
    """Search the team's past debug cases for a similar Verilator lint problem.

    Returns the top-k most similar cases (1 to 5) with root_cause, team_fix and a similarity score.
    """
    return tools.search_cases(query, k=max(1, min(k, 5)))


if __name__ == "__main__":
    mcp.run()
