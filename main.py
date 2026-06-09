"""
SOP Generator — Entry Point
────────────────────────────
Usage:
    python main.py --template templates/my_template.docx \
                   --doc-type fda_compliance \
                   --company-name "Acme Pharma Inc." \
                   --industry "Pharmaceutical" \
                   --system-name "LIMS v3.2"

Doc types:
    infosec        → Information Security Policy
    sdlc           → Software Development Lifecycle SOP
    fda_compliance → FDA 21 CFR Part 11 Compliance SOP
    qms            → Quality Management System SOP
"""

import argparse
import json
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from graph import graph

load_dotenv()


def parse_args():
    parser = argparse.ArgumentParser(description="SOP Document Generator")
    parser.add_argument("--template",     required=True,  help="Path to the DOCX/TXT template file")
    parser.add_argument("--doc-type",     required=True,
                        choices=["infosec", "sdlc", "fda_compliance", "qms"],
                        help="Type of SOP document to generate")
    parser.add_argument("--company-name", default="[COMPANY_NAME]", help="Company name")
    parser.add_argument("--industry",     default="General",         help="Industry sector")
    parser.add_argument("--system-name",  default="",                help="Name of the system being documented")
    parser.add_argument("--author",       default="",                help="Document author name")
    parser.add_argument("--department",   default="",                help="Responsible department")
    parser.add_argument("--version",      default="1.0",             help="Document version")
    return parser.parse_args()


def main():
    args = parse_args()

    company_info = {
        "name":        args.company_name,
        "industry":    args.industry,
        "system_name": args.system_name,
        "author":      args.author,
        "department":  args.department,
        "version":     args.version,
    }

    print("\n" + "═" * 60)
    print("  SOP Generator")
    print("═" * 60)
    print(f"  Template  : {args.template}")
    print(f"  Doc Type  : {args.doc_type}")
    print(f"  Company   : {args.company_name}")
    print("═" * 60 + "\n")

    # Initial state
    initial_state = {
        "messages":          [HumanMessage(content=f"Generate a {args.doc_type} SOP document.")],
        "template_path":     args.template,
        "doc_type":          args.doc_type,
        "company_info":      company_info,
        "template_structure": {},
        "draft_content":     {},
        "validation_passed": False,
        "validation_feedback": "",
        "output_path":       "",
        "retry_count":       0,
    }

    # Run the graph
    result = graph.invoke(initial_state)

    output = result.get("output_path", "")
    print("\n" + "═" * 60)
    if output:
        print(f"  ✅ Document generated successfully!")
        print(f"  📄 Output: {output}")
    else:
        print("  ⚠️  Generation completed but no output path found.")
    print("═" * 60 + "\n")

    return result


if __name__ == "__main__":
    main()
