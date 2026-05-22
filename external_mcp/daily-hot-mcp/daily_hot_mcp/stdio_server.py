from fastmcp import FastMCP
from daily_hot_mcp.tools import all_tools


server = FastMCP(name="daily-hot-mcp")

for tool in all_tools:
    server.add_tool(tool)


if __name__ == "__main__":
    server.run(transport="stdio")
