"""The MCP server: creates the FastMCP instance and registers every tool.

Run it on its own over stdio (for Claude Code):
    fastmcp run app/server.py:mcp
"""

from fastmcp import FastMCP

from app.tools import newsletter

mcp = FastMCP("nyc-today")

mcp.add_tool(newsletter.get_latest_issue)
mcp.add_tool(newsletter.search_picks)
mcp.add_tool(newsletter.get_team_stats)
