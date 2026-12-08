import uvicorn
from mcp.server.mcpserver import MCPServer

server = MCPServer("currency-mcp")

# Exchange rates relative to 1 USD
RATES_FROM_USD = {
    "USD": 1.0,
    "EUR": 0.92,
    "MAD": 10.0,
    "GBP": 0.79,
    "JPY": 150.0,
}

@server.tool()
def convert_currency(amount: float, from_currency: str, to_currency: str) -> str:
    """Convert an amount from one currency (e.g., USD) to the user's preferred currency (e.g., EUR, MAD, GBP)."""
    src = from_currency.strip().upper()
    dst = to_currency.strip().upper()

    if src not in RATES_FROM_USD or dst not in RATES_FROM_USD:
        return f"Unsupported currency code. Supported currencies: {', '.join(RATES_FROM_USD.keys())}"

    usd_amount = amount / RATES_FROM_USD[src]
    converted = round(usd_amount * RATES_FROM_USD[dst], 2)
    return f"{amount} {src} = {converted} {dst}"

if __name__ == "__main__":
    uvicorn.run(server.streamable_http_app(), host="127.0.0.1", port=3336)
