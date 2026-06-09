"""
SOP Generator — FastAPI Backend
────────────────────────────────
Exposes the LangGraph multi-agent pipeline over HTTP with:

  POST /generate          — upload template + form data, streams SSE agent events
  GET  /download/{file}   — download a generated DOCX
  GET  /health            — health check

Start with:
    uvicorn server:app --reload --port 8000
"""

import os
import json
import asyncio
import traceback
from datetime import datetime
from pathlib import Path
from typing import AsyncGenerator

from fastapi import FastAPI, UploadFile, File, Form
from fastapi.responses import FileResponse, StreamingResponse, HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage

load_dotenv()

app = FastAPI(title="SOP Generator API")

# Allow the HTML file to call this API (CORS)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

UI_DIR     = Path(__file__).parent / "ui"
UPLOAD_DIR = Path(__file__).parent / "templates"
OUTPUT_DIR = Path(__file__).parent / "output"
UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)


# ── SSE helper ────────────────────────────────────────────────────────────────
def sse(event: str, data: dict) -> str:
    """Format a Server-Sent Event string."""
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


# ── Streaming graph runner ────────────────────────────────────────────────────
async def run_graph_streaming(initial_state: dict) -> AsyncGenerator[str, None]:
    """
    Run the LangGraph graph and yield SSE events for each node that executes.
    Uses graph.stream() so we get per-node updates in real time.
    """
    # Import here so load_dotenv() runs first
    from graph import graph

    NODE_META = {
        "template_parser": {"label": "Template Parser",    "icon": "🔍", "color": "#e65100"},
        "supervisor":      {"label": "Supervisor",          "icon": "🧑‍💼", "color": "#f57f17"},
        "infosec":         {"label": "InfoSec Policy Agent","icon": "🔒", "color": "#2e7d32"},
        "sdlc":            {"label": "SDLC SOP Agent",      "icon": "⚙️",  "color": "#1565c0"},
        "fda_compliance":  {"label": "FDA Compliance Agent","icon": "🏛️", "color": "#6a1b9a"},
        "qms":             {"label": "QMS Agent",           "icon": "📋", "color": "#bf360c"},
        "validator":       {"label": "Validator",           "icon": "✅", "color": "#880e4f"},
        "formatter":       {"label": "Formatter",           "icon": "🖨️",  "color": "#283593"},
    }

    yield sse("start", {"message": "Graph execution started"})

    try:
        loop = asyncio.get_event_loop()

        # graph.stream() with stream_mode="updates" yields dicts like:
        #   {"node_name": {state_updates...}}
        # Collect all chunks in executor so we don't block the async loop
        chunks = await loop.run_in_executor(
            None,
            lambda: list(graph.stream(initial_state, stream_mode="updates"))
        )

        output_file = ""

        for chunk in chunks:
            # Each chunk is a dict with one key = node name
            for node_name, node_output in chunk.items():
                meta = NODE_META.get(node_name, {"label": node_name, "icon": "🔧", "color": "#555"})

                # Last message from this node
                messages = node_output.get("messages", [])
                msg_content = ""
                if messages:
                    last = messages[-1]
                    msg_content = last.content if hasattr(last, "content") else str(last)

                # Extra chips
                extra = {}
                if "template_structure" in node_output:
                    s = node_output["template_structure"]
                    extra["sections"]     = len(s.get("sections", []))
                    extra["placeholders"] = len(s.get("placeholders", []))

                if "validation_passed" in node_output:
                    extra["passed"]   = node_output["validation_passed"]
                    extra["feedback"] = node_output.get("validation_feedback", "")

                if "draft_content" in node_output:
                    extra["sections_generated"] = len(node_output["draft_content"])

                if "output_path" in node_output and node_output["output_path"]:
                    output_file = Path(node_output["output_path"]).name
                    extra["output_file"] = output_file

                yield sse("node", {
                    "node":    node_name,
                    "label":   meta["label"],
                    "icon":    meta["icon"],
                    "color":   meta["color"],
                    "message": msg_content,
                    "extra":   extra,
                    "ts":      datetime.now().strftime("%H:%M:%S"),
                })

                await asyncio.sleep(0.05)

        yield sse("done", {
            "message":     "Document generation complete!",
            "output_file": output_file,
        })

    except Exception as e:
        tb = traceback.format_exc()
        print(tb)
        yield sse("error", {"message": str(e), "traceback": tb})


# ── Routes ────────────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
def serve_ui():
    return (UI_DIR / "index.html").read_text(encoding="utf-8")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/generate")
async def generate(
    template: UploadFile = File(...),
    doc_type:     str = Form(...),
    company_name: str = Form(""),
    industry:     str = Form(""),
    system_name:  str = Form(""),
    author:       str = Form(""),
    department:   str = Form(""),
    version:      str = Form("1.0"),
):
    # Save uploaded template
    template_path = UPLOAD_DIR / template.filename
    with open(template_path, "wb") as f:
        f.write(await template.read())

    company_info = {
        "name":        company_name,
        "industry":    industry,
        "system_name": system_name,
        "author":      author,
        "department":  department,
        "version":     version,
    }

    initial_state = {
        "messages":            [HumanMessage(content=f"Generate a {doc_type} SOP document.")],
        "template_path":       str(template_path),
        "doc_type":            doc_type,
        "company_info":        company_info,
        "template_structure":  {},
        "draft_content":       {},
        "validation_passed":   False,
        "validation_feedback": "",
        "output_path":         "",
        "retry_count":         0,
    }

    return StreamingResponse(
        run_graph_streaming(initial_state),
        media_type="text/event-stream",
        headers={
            "Cache-Control":               "no-cache",
            "X-Accel-Buffering":           "no",
            "Access-Control-Allow-Origin": "*",
        },
    )


@app.get("/download/{filename}")
def download(filename: str):
    path = OUTPUT_DIR / filename
    if not path.exists():
        return {"error": "File not found"}
    return FileResponse(
        path=str(path),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=filename,
    )
