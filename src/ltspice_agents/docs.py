"""Bundled reference documentation.

Written for ltspice-agents — not ADI's proprietary LTspice help. Agents read
these before writing decks or schematics; `list_reference_docs` /
`get_reference` expose them over MCP, `doc`/`docs` over CLI.
"""

from __future__ import annotations

import os

_DOCS_DIR = os.path.join(os.path.dirname(__file__), "reference_docs")

ALIASES = {
    "syntax": "SPICE-SYNTAX",
    "netlist": "NETLIST-REFERENCE",
    "meas": "MEAS-REFERENCE",
    "measure": "MEAS-REFERENCE",
    "sim": "SIMULATION-COMMANDS",
    "simulation": "SIMULATION-COMMANDS",
    "trouble": "TROUBLESHOOTING-GUIDE",
    "troubleshooting": "TROUBLESHOOTING-GUIDE",
    "convergence": "TROUBLESHOOTING-GUIDE",
    "asc": "LTSPICE-FILE-FORMATS",
    "schematic": "LTSPICE-FILE-FORMATS",
    "formats": "LTSPICE-FILE-FORMATS",
    "raw": "RAW-FORMAT",
    "waveform": "RAW-FORMAT",
    "agents": "AGENT-GUIDE",
    "guide": "AGENT-GUIDE",
}


def list_docs() -> list[dict]:
    out = []
    if os.path.isdir(_DOCS_DIR):
        for name in sorted(os.listdir(_DOCS_DIR)):
            if name.endswith(".md"):
                doc_id = name[:-3]
                with open(os.path.join(_DOCS_DIR, name),
                          encoding="utf-8") as f:
                    first = f.readline().lstrip("# ").strip()
                out.append({"id": doc_id, "title": first})
    return out


def get_doc(doc_id: str) -> str:
    key = ALIASES.get(doc_id.lower(), doc_id.upper())
    path = os.path.join(_DOCS_DIR, key + ".md")
    if not os.path.isfile(path):
        raise KeyError(
            f"no doc {doc_id!r}; available: "
            + ", ".join(d["id"] for d in list_docs()))
    with open(path, encoding="utf-8") as f:
        return f.read()
