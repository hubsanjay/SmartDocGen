"""
Shared state definition for the SOP Generator graph.
All agents read from and write to this state.
"""

from typing import Annotated, Any
from typing_extensions import TypedDict
from langgraph.graph.message import add_messages


class SOPState(TypedDict):
    # ── Conversation / routing messages ──────────────────────────────────────
    messages: Annotated[list, add_messages]

    # ── User inputs ───────────────────────────────────────────────────────────
    template_path: str          # path to uploaded template file
    doc_type: str               # e.g. "infosec_policy", "sdlc_sop", "fda_compliance", "qms"
    company_info: dict          # e.g. {"name": "Acme Corp", "industry": "pharma", ...}

    # ── Parsed template structure (set by template_parser_agent) ─────────────
    template_structure: dict    # {"sections": [...], "placeholders": [...], "formatting": {...}}

    # ── Generated document content (set by specialist agents) ─────────────────
    draft_content: dict         # {"section_title": "content", ...}

    # ── Validation results (set by validator_agent) ───────────────────────────
    validation_passed: bool
    validation_feedback: str    # feedback sent back to supervisor on retry

    # ── Final output path (set by formatter_agent) ────────────────────────────
    output_path: str

    # ── Retry counter (guard against infinite loops) ──────────────────────────
    retry_count: int
