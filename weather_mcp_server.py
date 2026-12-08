import uvicorn
from mcp.server.mcpserver import MCPServer

server = MCPServer("weather-mcp")

WEATHER_DATA = {
    "barcelona": "Partly sunny, 19C-23C, light breeze, 15% chance of rain. Ideal for outdoor sightseeing with light indoor breaks.",
    "paris": "Overcast with occasional light showers, 12C-16C, 60% chance of rain. Prioritize indoor museums during afternoons.",
    "rabat": "Sunny and mild, 18C-22C, 10% chance of rain. Great conditions for outdoor landmarks.",
}

@server.tool()
def get_weather(destination: str, travel_dates: str = "upcoming trip") -> str:
    """Provide typical or forecasted weather conditions for travel dates to adapt outdoor vs indoor activities."""
    key = destination.strip().lower()
    forecast = WEATHER_DATA.get(
        key,
        "Mild temperatures around 20C with mixed sun and clouds, 25% chance of brief rain.",
    )
    return f"Weather for {destination.title()} ({travel_dates}): {forecast}"

if __name__ == "__main__":
    uvicorn.run(server.streamable_http_app(), host="127.0.0.1", port=3335)
