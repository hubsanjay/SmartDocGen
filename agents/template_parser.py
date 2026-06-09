"""
Template Parser Agent
─────────────────────
Reads the uploaded DOCX template and extracts:
  - Section headings (with hierarchy level)
  - Placeholder tokens  e.g. [COMPANY_NAME], [DATE], [VERSION]
  - Basic formatting metadata (fonts, margins — for the Formatter later)

Writes result into state["template_structure"].
"""

import re
import json
from docx import Document
from langchain_groq import ChatGroq
from langchain_core.messages import AIMessage
from state import SOPState


def _extract_from_docx(path: str) -> dict:
    """Parse DOCX file and return raw section/placeholder data."""
    doc = Document(path)
    sections = []
    placeholders = set()

    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue

        # Detect section headings by Word style
        style = para.style.name if para.style else ""
        level = 0
        if "Heading 1" in style:
            level = 1
        elif "Heading 2" in style:
            level = 2
        elif "Heading 3" in style:
            level = 3

        sections.append({"level": level, "title": text, "content": ""})

        # Find placeholders like [PLACEHOLDER] or {{placeholder}}
        found = re.findall(r"\[([A-Z_]+)\]|\{\{(\w+)\}\}", text)
        for match in found:
            token = match[0] or match[1]
            placeholders.add(token)

    return {
        "sections": sections,
        "placeholders": list(placeholders),
        "formatting": {
            "core_properties": {
                "title": doc.core_properties.title or "",
                "author": doc.core_properties.author or "",
            }
        },
    }


def template_parser_node(state: SOPState) -> dict:
    """LangGraph node: parse the uploaded template file."""
    template_path = state.get("template_path", "")

    if template_path.endswith(".docx"):
        structure = _extract_from_docx(template_path)
    else:
        # Fallback: use LLM to infer structure from a plain text template
        llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0)
        try:
            with open(template_path, "r", encoding="utf-8") as f:
                raw = f.read()
        except Exception:
            raw = ""

        prompt = f"""
You are a document analyst. Given this raw template text, extract:
1. A list of sections with their hierarchy level (1=main, 2=sub, 3=subsub) and title.
2. All placeholder tokens (words in [BRACKETS] or {{{{braces}}}}).

Return ONLY valid JSON in this exact format:
{{
  "sections": [{{"level": 1, "title": "Section Name", "content": ""}}],
  "placeholders": ["TOKEN1", "TOKEN2"],
  "formatting": {{}}
}}

Template:
{raw[:3000]}
"""
        response = llm.invoke(prompt)
        try:
            raw_json = re.search(r"\{.*\}", response.content, re.DOTALL).group()
            structure = json.loads(raw_json)
        except Exception:
            structure = {"sections": [], "placeholders": [], "formatting": {}}

    print(f"[template_parser] Found {len(structure['sections'])} sections, "
          f"{len(structure['placeholders'])} placeholders.")

    return {
        "template_structure": structure,
        "messages": [AIMessage(content=f"Template parsed: {len(structure['sections'])} sections found.")],
    }
