import asyncio
import streamlit as st
from agent import run_travel_agent_async

st.set_page_config(page_title="Agentic Travel Planner (MCP)", layout="wide")
st.title("Agentic Travel Planner (MCP)")

query = st.text_input(
    "Describe your trip",
    value="Plan a 5-day trip to Barcelona with an estimated budget and suggested activities.",
)

col1, col2 = st.columns(2)
with col1:
    currency = st.selectbox("Preferred Currency", ["USD", "EUR", "MAD", "GBP"], index=1)
with col2:
    max_budget = st.number_input(
        "Maximum Budget Constraint (0 = no limit)",
        min_value=0.0,
        value=0.0,
        step=50.0,
    )

if st.button("Plan My Trip"):
    if not query.strip():
        st.warning("Please enter a travel request.")
    else:
        with st.spinner("Coordinator and Critic agents are executing MCP tools..."):
            output, tool_calls, critic_reviews = asyncio.run(
                run_travel_agent_async(
                    user_request=query,
                    max_budget=max_budget,
                    currency=currency,
                )
            )

        st.subheader("MCP Tool Calls")
        if tool_calls:
            for idx, call in enumerate(tool_calls, start=1):
                with st.expander(
                    f"Call {idx} [{call['agent']}]: {call['tool']}", expanded=False
                ):
                    st.markdown("**Arguments:**")
                    st.json(call["args"])
                    st.markdown("**Observation:**")
                    st.code(call["output"], language="text")
        else:
            st.info("No external MCP tools were invoked.")

        st.subheader("Critic Agent Validation & Re-planning")
        for review in critic_reviews:
            status = "APPROVED" if review["approved"] else "REJECTED (Re-planning)"
            with st.expander(
                f"Attempt {review['attempt']} - {status}", expanded=True
            ):
                st.write(review["feedback"])

        st.subheader("Final Travel Plan")
        st.write(output)
