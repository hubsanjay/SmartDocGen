"""
SDLC SOP Agent
──────────────
Specialist for Software Development Lifecycle SOP documents.
Domain: dev process phases, change control, testing, CI/CD,
        code review, release management, defect tracking.
"""

import json, re
from langchain_groq import ChatGroq
from langchain_core.messages import AIMessage, SystemMessage, HumanMessage
from state import SOPState

_SYSTEM_PROMPT = """
You are an expert SDLC (Software Development Lifecycle) SOP writer with deep knowledge of:
- SDLC phases: Planning, Requirements, Design, Development, Testing, Deployment, Maintenance
- Change control and change advisory board (CAB) processes
- Code review and version control best practices (Git branching, PRs)
- Testing types: unit, integration, system, UAT, regression
- CI/CD pipeline governance
- Defect tracking and severity classification
- Release management and rollback procedures
- FDA 21 CFR Part 11 SDLC requirements for software validation (if applicable)

Your task: generate professional, audit-ready content for each section
of a Software Development Lifecycle SOP.

Rules:
- Use numbered procedures (Step 1, Step 2...) for process sections
- Reference specific roles (Developer, QA Engineer, Release Manager, etc.)
- Include decision criteria and approval gates
- Return ONLY valid JSON: {"section_title": "generated content", ...}
"""


def sdlc_node(state: SOPState) -> dict:
    """LangGraph node: generate SDLC SOP content."""
    structure    = state.get("template_structure", {})
    company      = state.get("company_info", {})
    feedback     = state.get("validation_feedback", "")

    sections     = structure.get("sections", [])
    placeholders = structure.get("placeholders", [])
    company_name = company.get("name", "[COMPANY_NAME]")

    section_list = "\n".join(
        f"  - {'  ' * s.get('level', 0)}{s['title']}" for s in sections if s.get("title")
    ) or "  - (No sections detected — generate standard SDLC SOP sections)"

    user_msg = f"""
Company: {company_name}
Industry: {company.get('industry', 'Software')}
Tech stack: {company.get('tech_stack', 'Not specified')}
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
        raw  = re.search(r"\{.*\}", response.content, re.DOTALL).group()
        draft = json.loads(raw)
    except Exception:
        draft = {s["title"]: response.content for s in sections[:1]} if sections else {}

    print(f"[sdlc_agent] Generated content for {len(draft)} sections.")

    return {
        "draft_content": draft,
        "messages": [AIMessage(content=f"SDLC SOP draft complete — {len(draft)} sections.")],
        "validation_feedback": "",
    }
