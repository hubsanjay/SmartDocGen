"""
Builds and compiles the full LangGraph multi-agent graph for SOP generation.

Node order:
  START
    → template_parser_agent
    → supervisor
    ↙   ↓   ↘   ↘
  infosec  sdlc  fda  qms   (conditional, based on doc_type)
    ↘   ↓   ↙   ↙
      validator
      ↓ (pass)      ↘ (fail → retry back to supervisor, max 2 retries)
    formatter
      → END
"""

from langgraph.graph import StateGraph, START, END
from state import SOPState

# ── Import all agent node functions ──────────────────────────────────────────
from agents.template_parser import template_parser_node
from agents.supervisor     import supervisor_node, route_from_supervisor
from agents.infosec        import infosec_node
from agents.sdlc           import sdlc_node
from agents.fda_compliance import fda_compliance_node
from agents.qms            import qms_node
from agents.validator      import validator_node, route_from_validator
from agents.formatter      import formatter_node


def build_graph():
    builder = StateGraph(SOPState)

    # ── Register nodes ────────────────────────────────────────────────────────
    builder.add_node("template_parser", template_parser_node)
    builder.add_node("supervisor",      supervisor_node)
    builder.add_node("infosec",         infosec_node)
    builder.add_node("sdlc",            sdlc_node)
    builder.add_node("fda_compliance",  fda_compliance_node)
    builder.add_node("qms",             qms_node)
    builder.add_node("validator",       validator_node)
    builder.add_node("formatter",       formatter_node)

    # ── Fixed edges ───────────────────────────────────────────────────────────
    builder.add_edge(START,             "template_parser")
    builder.add_edge("template_parser", "supervisor")

    # ── Supervisor → specialist (conditional) ─────────────────────────────────
    builder.add_conditional_edges(
        "supervisor",
        route_from_supervisor,
        {
            "infosec":        "infosec",
            "sdlc":           "sdlc",
            "fda_compliance": "fda_compliance",
            "qms":            "qms",
        },
    )

    # ── All specialists → validator ────────────────────────────────────────────
    for specialist in ["infosec", "sdlc", "fda_compliance", "qms"]:
        builder.add_edge(specialist, "validator")

    # ── Validator → formatter (pass) or back to supervisor (retry) ────────────
    builder.add_conditional_edges(
        "validator",
        route_from_validator,
        {
            "formatter":  "formatter",
            "supervisor": "supervisor",   # retry with feedback
        },
    )

    # ── Formatter → END ───────────────────────────────────────────────────────
    builder.add_edge("formatter", END)

    return builder.compile()


# Compiled graph — import this in main.py
graph = build_graph()
