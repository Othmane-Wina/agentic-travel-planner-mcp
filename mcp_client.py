import asyncio
from mcp import ClientSession
import mcp.client.streamable_http as shttp
from langchain_core.tools import StructuredTool

MCP_SERVERS = {
    "finance-mcp": "http://127.0.0.1:3333/mcp",
    "travel-search-mcp": "http://127.0.0.1:3334/mcp",
    "weather-mcp": "http://127.0.0.1:3335/mcp",
    "currency-mcp": "http://127.0.0.1:3336/mcp",
    "calculator-mcp": "http://127.0.0.1:3337/mcp",
}

_client_fn = getattr(shttp, "streamable_http_client", None) or getattr(
    shttp, "streamablehttp_client"
)


def _build_langchain_tool(server_url: str, mcp_tool) -> StructuredTool:
    tool_name = mcp_tool.name
    tool_desc = mcp_tool.description or f"Execute {tool_name}"
    input_schema = getattr(mcp_tool, "input_schema", None) or getattr(
        mcp_tool, "inputSchema", None
    )

    async def _invoke_mcp(**kwargs) -> str:
        async with _client_fn(server_url) as streams:
            read_stream, write_stream = streams[0], streams[1]
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                result = await session.call_tool(tool_name, arguments=kwargs)
                texts = [c.text for c in result.content if hasattr(c, "text")]
                return "\n".join(texts) if texts else str(result.content)

    return StructuredTool.from_function(
        coroutine=_invoke_mcp,
        name=tool_name,
        description=tool_desc,
        args_schema=input_schema,
    )


async def load_mcp_tools() -> list[StructuredTool]:
    tools: list[StructuredTool] = []
    for _, url in MCP_SERVERS.items():
        async with _client_fn(url) as streams:
            read_stream, write_stream = streams[0], streams[1]
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                response = await session.list_tools()
                for mcp_tool in response.tools:
                    tools.append(_build_langchain_tool(url, mcp_tool))
    return tools


if __name__ == "__main__":
    loaded = asyncio.run(load_mcp_tools())
    print(f"Loaded {len(loaded)} MCP tools:", [t.name for t in loaded])
