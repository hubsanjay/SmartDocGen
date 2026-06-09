# SOP Generator

Multi-agent LangGraph app for generating FDA-regulatory SOP documents from templates.

## Setup

```powershell
cd sop-generator
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
# Edit .env and add your GOOGLE_API_KEY
```

## Usage

```powershell
python main.py \
  --template templates/my_template.docx \
  --doc-type fda_compliance \
  --company-name "Acme Pharma Inc." \
  --industry "Pharmaceutical" \
  --system-name "LIMS v3.2"
```

### Doc types

| `--doc-type`     | Document                              |
|------------------|---------------------------------------|
| `infosec`        | Information Security Policy           |
| `sdlc`           | Software Development Lifecycle SOP    |
| `fda_compliance` | FDA 21 CFR Part 11 Compliance SOP     |
| `qms`            | Quality Management System SOP         |

Output is saved to `output/` with the filename `{doc_type}_{date}_v{version}.docx`.

## Project Structure

```
sop-generator/
├── main.py               # Entry point (CLI)
├── graph.py              # LangGraph graph definition
├── state.py              # Shared SOPState TypedDict
├── agents/
│   ├── template_parser.py  # Parses uploaded DOCX template
│   ├── supervisor.py       # Routes to specialist agents
│   ├── infosec.py          # InfoSec Policy specialist
│   ├── sdlc.py             # SDLC SOP specialist
│   ├── fda_compliance.py   # FDA 21 CFR Part 11 specialist
│   ├── qms.py              # QMS specialist
│   ├── validator.py        # Validates draft completeness
│   └── formatter.py        # Outputs final DOCX file
├── templates/            # Put your template files here
├── output/               # Generated documents appear here
└── requirements.txt
```
