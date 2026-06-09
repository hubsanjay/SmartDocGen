"""
Information Security Policy Agent
──────────────────────────────────
Specialist for generating Information Security Policy documents.
Domain: ISO 27001, access controls, risk management, incident response,
        data classification, business continuity.
"""

import json
from langchain_groq import ChatGroq
from langchain_core.messages import AIMessage, SystemMessage, HumanMessage
from state import SOPState

_SYSTEM_PROMPT = """
You are an expert Information Security Policy writer with deep knowledge of:
- ISO/IEC 27001:2022 information security controls
- NIST Cybersecurity Framework
- Access control and identity management
- Risk assessment and risk treatment
- Incident response and business continuity
- Data classification and handling
- Vendor and third-party security

Your task: generate professional, regulation-ready content for each section
of an Information Security Policy document.

Rules:
- Be specific and actionable — avoid vague statements
- Reference relevant ISO 27001 controls (e.g. A.9.1.1) where appropriate
- Use formal, professional language suitable for regulatory review
- Fill every section provided — do not skip any
- Return ONLY valid JSON: {"section_title": "generated content", ...}
"""


def infosec_node(state: SOPState) -> dict:
    """LangGraph node: generate Information Security Policy content."""
    structure   = state.get("template_structure", {})
    company     = state.get("company_info", {})
    feedback    = state.get("validation_feedback", "")

    sections = structure.get("sections", [])
    placeholders = structure.get("placeholders", [])
    company_name = company.get("name", "[COMPANY_NAME]")

    section_list = "\n".join(
        f"  - {'  ' * s.get('level', 0)}{s['title']}" for s in sections if s.get("title")
    ) or "  - (No sections detected — generate standard InfoSec Policy sections)"

    user_msg = f"""
Company: {company_name}
Industry: {company.get('industry', 'General')}
Additional context: {json.dumps(company, indent=2)}

Placeholders to fill: {', '.join(placeholders) or 'None'}

Document sections to generate content for:
{section_list}
"""

    if feedback:
        user_msg += f"\n\nPrevious validation feedback to fix:\n{feedback}"

    llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0.2)
    messages = [
        SystemMessage(content=_SYSTEM_PROMPT),
        HumanMessage(content=user_msg),
    ]

    response = llm.invoke(messages)

    # Try to parse JSON; fall back to raw content keyed by section
    try:
        import re
        raw = re.search(r"\{.*\}", response.content, re.DOTALL).group()
        draft = json.loads(raw)
    except Exception:
        draft = {s["title"]: response.content for s in sections[:1]} if sections else {}

    print(f"[infosec_agent] Generated content for {len(draft)} sections.")

    return {
        "draft_content": draft,
        "messages": [AIMessage(content=f"InfoSec Policy draft complete — {len(draft)} sections.")],
        "validation_feedback": "",  # clear previous feedback
    }
