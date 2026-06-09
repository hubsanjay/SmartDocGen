"""
Supervisor Agent
────────────────
Reads the current state (doc_type, template_structure, validation_feedback)
and decides which specialist node to call next.

Uses structured output so the routing decision is always a clean string,
not free-form text.
"""

from typing import Literal
from pydantic import BaseModel
from langchain_groq import ChatGroq
from langchain_core.messages import AIMessage, SystemMessage, HumanMessage
from state import SOPState

MAX_RETRIES = 2

# ── Structured routing decision ───────────────────────────────────────────────
class RouteDecision(BaseModel):
    destination: Literal["infosec", "sdlc", "fda_compliance", "qms"]
    reasoning: str


_SUPERVISOR_SYSTEM = """
You are an orchestration supervisor for an SOP document generation system.
Your job is to choose which specialist agent should generate the document content.

Available specialists:
- infosec        → Information Security Policy (ISO 27001, access controls, risk management)
- sdlc           → Software Development Lifecycle SOP (dev process, change control, testing)
- fda_compliance → FDA Regulatory documents (21 CFR Part 11, audit trails, electronic records)
- qms            → Quality Management System (CAPA, deviation reports, training records)

Base your decision on the doc_type field provided.
Always return valid JSON matching the RouteDecision schema.
"""


def supervisor_node(state: SOPState) -> dict:
    """LangGraph node: decide which specialist to invoke."""
    doc_type = state.get("doc_type", "")
    feedback = state.get("validation_feedback", "")
    retry    = state.get("retry_count", 0)

    llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0)
    supervisor_llm = llm.with_structured_output(RouteDecision)

    user_msg = f"doc_type: {doc_type}"
    if feedback:
        user_msg += f"\n\nValidator feedback (retry #{retry}): {feedback}"

    messages = [
        SystemMessage(content=_SUPERVISOR_SYSTEM),
        HumanMessage(content=user_msg),
    ]

    decision: RouteDecision = supervisor_llm.invoke(messages)
    # Handle both Pydantic model and plain dict responses
    dest = decision.destination if hasattr(decision, "destination") else decision["destination"]
    print(f"[supervisor] → {dest}  (reason: {decision.reasoning[:80] if hasattr(decision, 'reasoning') else ''})")

    return {
        "messages": [AIMessage(content=dest)],
        "retry_count": retry + (1 if feedback else 0),
    }


def route_from_supervisor(state: SOPState) -> str:
    """Conditional edge: reads the last supervisor message to get the route."""
    last_msg = state["messages"][-1]
    route = last_msg.content.strip()

    # Safety: if retry count exceeded, default to the doc_type directly
    if state.get("retry_count", 0) > MAX_RETRIES:
        print(f"[supervisor] Max retries reached — forcing route to {state.get('doc_type')}")
        return state.get("doc_type", "qms")

    valid = {"infosec", "sdlc", "fda_compliance", "qms"}
    return route if route in valid else state.get("doc_type", "qms")
