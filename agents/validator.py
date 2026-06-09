"""
Validator Agent
───────────────
Reviews the draft_content produced by a specialist agent and checks:
  1. All template sections have been filled (no empty sections)
  2. No unfilled placeholder tokens remain (e.g. [COMPANY_NAME] still present)
  3. Required regulatory phrases are present (domain-specific checks)
  4. Minimum content length per section

Sets state["validation_passed"] = True/False
Sets state["validation_feedback"] with specific issues if failed.
"""

import json, re
from langchain_groq import ChatGroq
from langchain_core.messages import AIMessage, SystemMessage, HumanMessage
from pydantic import BaseModel
from state import SOPState

_SYSTEM_PROMPT = """
You are a regulatory document quality assurance reviewer.
Your job is to validate that a generated SOP document draft is complete and regulation-ready.

Check for:
1. All required sections are present and non-empty
2. No placeholder tokens like [COMPANY_NAME] or {{placeholder}} remain unfilled
3. Regulatory language is appropriate for the document type:
   - FDA docs: must reference specific CFR clauses
   - InfoSec: must reference specific ISO 27001 controls
   - SDLC: must include process steps with defined roles
   - QMS: must include CAPA/deviation procedures
4. Each section has substantive content (not just a heading or one sentence)

Return ONLY valid JSON:
{
  "passed": true/false,
  "issues": ["issue 1", "issue 2", ...],
  "summary": "brief summary of the review"
}
"""


class ValidationResult(BaseModel):
    passed: bool
    issues: list[str]
    summary: str


def validator_node(state: SOPState) -> dict:
    """LangGraph node: validate the draft document content."""
    draft       = state.get("draft_content", {})
    structure   = state.get("template_structure", {})
    doc_type    = state.get("doc_type", "")

    # ── Quick structural checks (no LLM needed) ───────────────────────────────
    issues = []

    # Check for empty sections
    empty = [k for k, v in draft.items() if not str(v).strip()]
    if empty:
        issues.append(f"Empty sections: {', '.join(empty)}")

    # Check for unfilled placeholders in any content
    all_content = " ".join(str(v) for v in draft.values())
    remaining_tokens = re.findall(r"\[[A-Z_]{3,}\]|\{\{\w+\}\}", all_content)
    if remaining_tokens:
        issues.append(f"Unfilled placeholders found: {', '.join(set(remaining_tokens))}")

    # Check all template sections are covered
    required_sections = [s["title"] for s in structure.get("sections", []) if s.get("title")]
    missing = [s for s in required_sections if s not in draft]
    if missing:
        issues.append(f"Missing sections from template: {', '.join(missing[:5])}")

    # ── LLM deep review ──────────────────────────────────────────────────────
    llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0)
    draft_preview = json.dumps(
        {k: v[:300] + "..." if len(str(v)) > 300 else v for k, v in list(draft.items())[:6]},
        indent=2
    )

    user_msg = f"""
Document type: {doc_type}
Draft content preview (first 6 sections):
{draft_preview}

Structural issues already detected: {issues if issues else 'None'}
"""

    response = llm.invoke([
        SystemMessage(content=_SYSTEM_PROMPT),
        HumanMessage(content=user_msg),
    ])

    try:
        raw    = re.search(r"\{.*\}", response.content, re.DOTALL).group()
        result = json.loads(raw)
        llm_issues = result.get("issues", [])
        llm_passed = result.get("passed", True)
        summary    = result.get("summary", "")
    except Exception:
        llm_issues = []
        llm_passed = True
        summary    = "LLM review parse error — using structural checks only."

    # Combine both checks
    all_issues = issues + llm_issues
    passed     = len(issues) == 0 and llm_passed

    feedback = "; ".join(all_issues) if all_issues else ""

    print(f"[validator] {'✅ PASSED' if passed else '❌ FAILED'} — {summary}")
    if all_issues:
        for i in all_issues:
            print(f"  • {i}")

    return {
        "validation_passed":   passed,
        "validation_feedback": feedback,
        "messages": [AIMessage(
            content=f"Validation {'passed' if passed else 'failed'}: {summary}"
        )],
    }


def route_from_validator(state: SOPState) -> str:
    """Conditional edge: pass to formatter or retry via supervisor."""
    if state.get("validation_passed", False):
        return "formatter"
    if state.get("retry_count", 0) >= 2:
        # Force through after max retries to avoid infinite loop
        print("[validator] Max retries reached — passing to formatter anyway.")
        return "formatter"
    return "supervisor"
