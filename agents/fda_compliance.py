"""
FDA Compliance Agent
─────────────────────
Specialist for FDA regulatory SOP documents.
Domain: 21 CFR Part 11 (electronic records & signatures),
        21 CFR Part 820 (QSR), audit trails, validation protocols,
        GxP (GMP/GLP/GCP) documentation requirements.
"""

import json, re
from langchain_groq import ChatGroq
from langchain_core.messages import AIMessage, SystemMessage, HumanMessage
from state import SOPState

_SYSTEM_PROMPT = """
You are an expert FDA regulatory affairs writer specialising in:
- 21 CFR Part 11: Electronic Records and Electronic Signatures
  - Audit trail requirements (§11.10(e))
  - Access controls and user authentication (§11.10(d))
  - System validation requirements (§11.10(a))
  - Record retention and archiving (§11.10(c))
  - Signature manifestations (§11.50)
- 21 CFR Part 820: Quality System Regulation
- GxP (GMP, GLP, GCP) documentation best practices
- Computer System Validation (CSV) — IQ, OQ, PQ protocols
- FDA Data Integrity guidance (ALCOA+ principles)
- EU Annex 11 equivalents where relevant

Your task: generate audit-ready, FDA-compliant content for each section.

Rules:
- Cite specific CFR clauses inline (e.g., "Per 21 CFR §11.10(e)...")
- Use precise regulatory language — this content will be reviewed by FDA auditors
- Include definition sections for key terms where appropriate
- Specify record retention periods where required by regulation
- Return ONLY valid JSON: {"section_title": "generated content", ...}
"""


def fda_compliance_node(state: SOPState) -> dict:
    """LangGraph node: generate FDA compliance document content."""
    structure    = state.get("template_structure", {})
    company      = state.get("company_info", {})
    feedback     = state.get("validation_feedback", "")

    sections     = structure.get("sections", [])
    placeholders = structure.get("placeholders", [])
    company_name = company.get("name", "[COMPANY_NAME]")

    section_list = "\n".join(
        f"  - {'  ' * s.get('level', 0)}{s['title']}" for s in sections if s.get("title")
    ) or "  - (No sections — generate standard 21 CFR Part 11 SOP sections)"

    user_msg = f"""
Company: {company_name}
Industry: {company.get('industry', 'Pharmaceutical / Medical Device')}
System being validated: {company.get('system_name', 'Enterprise Software System')}
Additional context: {json.dumps(company, indent=2)}

Placeholders to fill: {', '.join(placeholders) or 'None'}

Document sections to generate content for:
{section_list}
"""

    if feedback:
        user_msg += f"\n\nPrevious validation feedback to fix:\n{feedback}"

    llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0.1)
    response = llm.invoke([
        SystemMessage(content=_SYSTEM_PROMPT),
        HumanMessage(content=user_msg),
    ])

    try:
        raw   = re.search(r"\{.*\}", response.content, re.DOTALL).group()
        draft = json.loads(raw)
    except Exception:
        draft = {s["title"]: response.content for s in sections[:1]} if sections else {}

    print(f"[fda_compliance_agent] Generated content for {len(draft)} sections.")

    return {
        "draft_content": draft,
        "messages": [AIMessage(content=f"FDA Compliance doc draft complete — {len(draft)} sections.")],
        "validation_feedback": "",
    }
