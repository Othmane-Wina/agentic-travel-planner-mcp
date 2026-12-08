import uvicorn
from mcp.server.mcpserver import MCPServer

server = MCPServer("travel-search-mcp")

DESTINATIONS = {
    "barcelona": {
        "outdoor": ["Park Guell", "Barceloneta Beach", "Gothic Quarter Walking Tour", "Montjuic Magic Fountain"],
        "indoor": ["Sagrada Familia", "Picasso Museum", "La Boqueria Market", "Casa Batllo"],
    },
    "paris": {
        "outdoor": ["Eiffel Tower Gardens", "Seine River Cruise", "Montmartre Walk"],
        "indoor": ["Louvre Museum", "Musee d'Orsay", "Sainte-Chapelle"],
    },
    "rabat": {
        "outdoor": ["Kasbah of the Udayas", "Hassan Tower", "Chellah Gardens"],
        "indoor": ["Mohammed VI Museum of Modern and Contemporary Art", "Rabat Medina Souks"],
    },
}

@server.tool()
def search_destination(destination: str) -> str:
    """Retrieve tourist attractions, landmarks, and indoor/outdoor activities for a destination."""
    key = destination.strip().lower()
    if key in DESTINATIONS:
        data = DESTINATIONS[key]
        return (
            f"Attractions in {destination.title()}:\n"
            f"- Outdoor activities: {', '.join(data['outdoor'])}\n"
            f"- Indoor activities: {', '.join(data['indoor'])}"
        )
    return (
        f"Attractions in {destination.title()}:\n"
        f"- Outdoor activities: Historic Old Town Walking Tour, Central Botanical Park, Waterfront Promenade\n"
        f"- Indoor activities: National History Museum, Local Covered Food Market, Contemporary Art Gallery"
    )

if __name__ == "__main__":
    uvicorn.run(server.streamable_http_app(), host="127.0.0.1", port=3334)
