# Agentic Travel Planning Assistant (LangChain + MCP)

An agentic travel planner built with LangChain, Ollama, Streamlit, and five independent Model Context Protocol (MCP) tool servers.

## Architecture
- **Coordinator Agent (`agent.py`)**: Interprets travel requests, discovers and invokes MCP tools dynamically, and generates a day-by-day itinerary.
- **Critic Agent (`agent.py`)**: Validates itineraries against weather conditions, currency conversion, and budget constraints, triggering automatic re-planning when limits are exceeded.
- **MCP Tool Servers**:
  - `budget_mcp_server.py` (`finance-mcp`, port `3333`): Estimates base travel cost in USD.
  - `travel_search_mcp_server.py` (`travel-search-mcp`, port `3334`): Retrieves indoor and outdoor destination activities.
  - `weather_mcp_server.py` (`weather-mcp`, port `3335`): Provides forecast conditions to adapt activities.
  - `currency_mcp_server.py` (`currency-mcp`, port `3336`): Converts estimated costs into the user's preferred currency.
  - `calculator_mcp_server.py` (`calculator-mcp`, port `3337`): Evaluates arithmetic expressions safely via AST parsing.
- **Streamlit GUI (`app.py`)**: Interactive interface displaying tool call arguments, MCP observations, critic validation rounds, and the final travel plan.

## Running the Project
1. Create and activate a virtual environment, then install dependencies:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt



