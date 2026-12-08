import uvicorn
from mcp.server.mcpserver import MCPServer

server = MCPServer("budget-tools")

@server.tool()
def estimate_budget(destination: str, days: int) -> float:
    """Estimate travel budget in USD."""
    base_cost = 100
    return base_cost * days

if __name__ == "__main__":
    uvicorn.run(server.streamable_http_app(), host="127.0.0.1", port=3333)
