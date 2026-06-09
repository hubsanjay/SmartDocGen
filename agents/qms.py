"""
QMS Agent
─────────
Specialist for Quality Management System documents.
Domain: CAPA (Corrective and Preventive Action), deviation reports,
        training records, document control, supplier qualification,
        internal audits, management review.
"""

import json, re
from langchain_groq import ChatGroq
from langchain_core.messages import AIMessage, SystemMessage, HumanMessage
from state import SOPState

_SYSTEM_PROMPT = """
You are an expert Quality Management System (QMS) SOP writer with deep knowledge of:
- CAPA (Corrective and Preventive Action) processes — root cause analysis, effectiveness checks
- Deviation and non-conformance reporting procedures
- Document control and version management (ISO 9001 / 21 CFR Part 820)
- Training records and competency assessments
- Supplier qualification and vendor management
- Internal audit planning and execution
- Management review inputs and outputs
- Risk-based thinking (ISO 9001:2015 Clause 6)
- Change control for QMS documents

Your task: generate thorough, audit-ready QMS SOP content for each section.

Rules:
- Define roles and responsibilities clearly (e.g., Quality Manager, Operator, Auditor)
- Include process flowcharts described in text (step-by-step numbered procedures)
- Reference ISO 9001:2015 clauses or 21 CFR Part 820 sections where relevant
- Include timelines and escalation paths for each process
- Return ONLY valid JSON: {"section_title": "generated content", ...}
"""


def qms_node(state: SOPState) -> dict:
    """LangGraph node: generate QMS document content."""
    structure    = state.get("template_structure", {})
    company      = state.get("company_info", {})
    feedback     = state.get("validation_feedback", "")

    sections     = structure.get("sections", [])
    placeholders = structure.get("placeholders", [])
    company_name = company.get("name", "[COMPANY_NAME]")

    section_list = "\n".join(
        f"  - {'  ' * s.get('level', 0)}{s['title']}" for s in sections if s.get("title")
    ) or "  - (No sections — generate standard QMS SOP sections)"

    user_msg = f"""
Company: {company_name}
Industry: {company.get('industry', 'Manufacturing / Healthcare')}
QMS standard: {company.get('qms_standard', 'ISO 9001:2015')}
Additional context: {json.dumps(company, indent=2)}

Placeholders to fill: {', '.join(placeholders) or 'None'}

Document sections to generate content for:
{section_list}
"""

    if feedback:
        user_msg += f"\n\nPrevious validation feedback to fix:\n{feedback}"

    llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0.2)
    response = llm.invoke([
        SystemMessage(content=_SYSTEM_PROMPT),
        HumanMessage(content=user_msg),
    ])

    try:
        raw   = re.search(r"\{.*\}", response.content, re.DOTALL).group()
        draft = json.loads(raw)
    except Exception:
        draft = {s["title"]: response.content for s in sections[:1]} if sections else {}

    print(f"[qms_agent] Generated content for {len(draft)} sections.")

    return {
        "draft_content": draft,
        "messages": [AIMessage(content=f"QMS doc draft complete — {len(draft)} sections.")],
        "validation_feedback": "",
    }
