import asyncio
import json
import os
import uuid
import httpx
from pydantic import Field
from langchain.agents import create_agent
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.outputs import ChatGeneration, ChatResult
from mcp_client import load_mcp_tools

PLANNER_SYSTEM_PROMPT = """
You are a travel planning coordinator agent.
Before writing any travel plan, gather real data using your MCP tools:
1. Call `search_destination` to get attractions and indoor/outdoor activities.
2. Call `get_weather` to check weather conditions and adapt outdoor vs indoor activities.
3. Call `estimate_budget` with the exact trip `destination` and `days` to get the base cost in USD.
4. If a preferred currency other than USD is requested, call `convert_currency` using the exact USD amount returned by `estimate_budget`.

Write a complete day-by-day travel itinerary based strictly on the tool outputs, ending with a clear `Total Estimated Cost:` line. Do not repeat system instructions in your final answer.
"""

CRITIC_SYSTEM_PROMPT = """
You are a travel itinerary critic agent.
Check whether the proposed itinerary lists concrete activities adapted to the weather and stays within the Verified MCP Cost and Budget Constraint.
If the Verified MCP Cost is within the Budget Constraint and the itinerary is complete, reply with: APPROVED
Otherwise, reply starting with: REJECTED:
"""


class OllamaToolChatModel(BaseChatModel):
    model: str = "qwen2.5:1.5b"
    base_url: str = "http://localhost:11434"
    temperature: float = 0.0
    bound_tools: list[dict] = Field(default_factory=list)

    @property
    def _llm_type(self) -> str:
        return "ollama-tool-chat"

    def bind_tools(self, tools, **kwargs):
        formatted_tools = []
        for t in tools:
            schema = (
                t.args_schema
                if isinstance(t.args_schema, dict)
                else {"type": "object", "properties": {}}
            )
            formatted_tools.append(
                {
                    "type": "function",
                    "function": {
                        "name": t.name,
                        "description": t.description or "",
                        "parameters": schema,
                    },
                }
            )
        return self.model_copy(update={"bound_tools": formatted_tools})

    def _format_messages(self, messages: list[BaseMessage]) -> list[dict]:
        formatted = []
        for m in messages:
            if isinstance(m, SystemMessage):
                formatted.append({"role": "system", "content": str(m.content)})
            elif isinstance(m, HumanMessage):
                formatted.append({"role": "user", "content": str(m.content)})
            elif isinstance(m, AIMessage):
                entry: dict = {"role": "assistant", "content": str(m.content or "")}
                if m.tool_calls:
                    entry["tool_calls"] = [
                        {
                            "function": {
                                "name": tc["name"],
                                "arguments": tc["args"],
                            }
                        }
                        for tc in m.tool_calls
                    ]
                formatted.append(entry)
            elif isinstance(m, ToolMessage):
                formatted.append({"role": "tool", "content": str(m.content)})
        return formatted

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager=None,
        **kwargs,
    ) -> ChatResult:
        payload: dict = {
            "model": self.model,
            "messages": self._format_messages(messages),
            "stream": False,
            "options": {"temperature": self.temperature},
        }
        if self.bound_tools:
            payload["tools"] = self.bound_tools

        response = httpx.post(
            f"{self.base_url}/api/chat",
            json=payload,
            timeout=120.0,
        )
        response.raise_for_status()
        data = response.json()
        msg_data = data.get("message", {})

        tool_calls = []
        for tc in msg_data.get("tool_calls") or []:
            fn = tc.get("function", {})
            args = fn.get("arguments", {})
            if isinstance(args, str):
                args = json.loads(args)
            tool_calls.append(
                {
                    "id": f"call_{uuid.uuid4().hex[:8]}",
                    "name": fn.get("name", ""),
                    "args": args,
                    "type": "tool_call",
                }
            )

        ai_msg = AIMessage(
            content=msg_data.get("content", ""),
            tool_calls=tool_calls,
        )
        return ChatResult(generations=[ChatGeneration(message=ai_msg)])


def _extract_trace(result: dict, agent_role: str) -> tuple[str, list[dict]]:
    tool_calls_log = []
    calls_by_id = {}
    final_output = ""
    for msg in result["messages"]:
        if hasattr(msg, "tool_calls") and msg.tool_calls:
            for tc in msg.tool_calls:
                entry = {
                    "agent": agent_role,
                    "tool": tc.get("name"),
                    "args": tc.get("args"),
                    "output": "",
                }
                tool_calls_log.append(entry)
                if tc.get("id"):
                    calls_by_id[tc["id"]] = entry
        elif getattr(msg, "type", "") == "tool":
            tc_id = getattr(msg, "tool_call_id", None)
            if tc_id and tc_id in calls_by_id:
                calls_by_id[tc_id]["output"] = str(msg.content)
        elif getattr(msg, "type", "") == "ai" and msg.content:
            final_output = str(msg.content)
    return final_output, tool_calls_log


def _parse_converted_amount(text: str, target_currency: str) -> float | None:
    if "=" in text and f" {target_currency.upper()}" in text:
        try:
            rhs = text.split("=")[1].strip().split()[0]
            return float(rhs)
        except (ValueError, IndexError):
            return None
    return None


async def run_travel_agent_async(
    user_request: str,
    max_budget: float = 0.0,
    currency: str = "USD",
    max_revisions: int = 2,
) -> tuple[str, list[dict], list[dict]]:
    tools = await load_mcp_tools()
    tools_by_name = {t.name: t for t in tools}

    llm = OllamaToolChatModel(
        model=os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b"),
        base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        temperature=0.0,
    )

    planner_agent = create_agent(
        model=llm,
        tools=tools,
        system_prompt=PLANNER_SYSTEM_PROMPT,
    )
    critic_agent = create_agent(
        model=llm,
        tools=tools,
        system_prompt=CRITIC_SYSTEM_PROMPT,
    )

    all_tool_calls: list[dict] = []
    critic_reviews: list[dict] = []
    target_curr = currency.upper()

    budget_clause = (
        f"\nStrict Budget Constraint: Total cost MUST NOT exceed {max_budget} {target_curr}."
        if max_budget > 0
        else f"\nPreferred Currency: {target_curr}."
    )
    current_prompt = f"{user_request}{budget_clause}"
    draft_plan = ""

    for attempt in range(1, max_revisions + 2):
        planner_res = await planner_agent.ainvoke(
            {"messages": [{"role": "user", "content": current_prompt}]}
        )
        draft_plan, planner_calls = _extract_trace(
            planner_res, f"Coordinator (Attempt {attempt})"
        )
        all_tool_calls.extend(planner_calls)

        usd_cost = None
        days_used = 1
        verified_cost = None

        for call in planner_calls:
            if call["tool"] == "estimate_budget":
                try:
                    usd_cost = float(call["output"].strip())
                    days_used = max(1, int(call["args"].get("days", 1)))
                except (ValueError, TypeError):
                    pass

        if usd_cost is not None:
            if target_curr == "USD":
                verified_cost = usd_cost
            else:
                for call in planner_calls:
                    if call["tool"] == "convert_currency":
                        try:
                            amt = float(call["args"].get("amount", -1))
                        except (ValueError, TypeError):
                            amt = -1
                        if abs(amt - usd_cost) < 0.01:
                            verified_cost = _parse_converted_amount(
                                call["output"], target_curr
                            )
                            break

                if verified_cost is None and "convert_currency" in tools_by_name:
                    conv_args = {
                        "amount": usd_cost,
                        "from_currency": "USD",
                        "to_currency": target_curr,
                    }
                    conv_out = str(
                        await tools_by_name["convert_currency"].ainvoke(conv_args)
                    )
                    all_tool_calls.append(
                        {
                            "agent": f"Critic (Attempt {attempt})",
                            "tool": "convert_currency",
                            "args": conv_args,
                            "output": conv_out,
                        }
                    )
                    verified_cost = _parse_converted_amount(conv_out, target_curr)

        if verified_cost is None:
            approved = False
            verdict = (
                f"REJECTED: No verified MCP budget was produced in {target_curr}. "
                f"Call `estimate_budget` and `convert_currency` first."
            )
            current_prompt = (
                f"{user_request}{budget_clause}\n\n"
                f"Previous attempt failed: {verdict}"
            )
        elif max_budget > 0 and verified_cost > max_budget:
            approved = False
            daily_cost = verified_cost / days_used
            suggested_days = max(1, int(max_budget // daily_cost))
            verdict = (
                f"REJECTED: Verified MCP cost is {verified_cost} {target_curr} ({usd_cost} USD), "
                f"which exceeds your maximum budget of {max_budget} {target_curr}. "
                f"Re-planning with trip duration reduced to {suggested_days} day(s)."
            )
            current_prompt = (
                f"Plan a {suggested_days}-day trip to the destination requested in '{user_request}'.\n"
                f"Strict Budget Constraint: Total cost MUST NOT exceed {max_budget} {target_curr}.\n"
                f"Call `estimate_budget` with days={suggested_days}, then call `convert_currency` "
                f"to convert that exact USD amount to {target_curr}, and call `search_destination` "
                f"and `get_weather`. Write a complete {suggested_days}-day itinerary."
            )
        else:
            critic_prompt = (
                f"Budget Constraint: {'Max ' + str(max_budget) + ' ' + target_curr if max_budget > 0 else 'None'}\n"
                f"Verified MCP Cost: {verified_cost} {target_curr}\n\n"
                f"Proposed Itinerary:\n{draft_plan}"
            )
            critic_res = await critic_agent.ainvoke(
                {"messages": [{"role": "user", "content": critic_prompt}]}
            )
            verdict, critic_calls = _extract_trace(
                critic_res, f"Critic (Attempt {attempt})"
            )
            all_tool_calls.extend(critic_calls)
            approved = verdict.strip().upper().startswith("APPROVED")

        critic_reviews.append(
            {
                "attempt": attempt,
                "approved": approved,
                "feedback": verdict,
            }
        )

        if approved:
            break

    return draft_plan, all_tool_calls, critic_reviews


def run_travel_agent(user_request: str) -> str:
    output, _, _ = asyncio.run(run_travel_agent_async(user_request))
    return output