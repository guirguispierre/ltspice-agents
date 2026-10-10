"""Shared result contracts.

Every CLI/MCP result carries the same envelope: a `data` payload plus an
`evidence` block describing provenance, what was observed vs derived vs
inferred, and the limitations of the answer. Missing coverage is reported as
`unknown`, never silently treated as absence.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any


@dataclass
class Evidence:
    """Provenance attached to every tool result."""

    sources: list[dict[str, Any]] = field(default_factory=list)
    """What the answer came from: file paths, engine ids, formats, commands."""

    limitations: list[str] = field(default_factory=list)
    """Known gaps or caveats a caller must not silently ignore."""

    unknowns: list[str] = field(default_factory=list)
    """Things examined but not established — distinct from 'absent'."""

    def source(self, kind: str, **kw: Any) -> None:
        self.sources.append({"kind": kind, **kw})

    def limitation(self, text: str) -> None:
        if text not in self.limitations:
            self.limitations.append(text)

    def unknown(self, text: str) -> None:
        if text not in self.unknowns:
            self.unknowns.append(text)


@dataclass
class ToolError(Exception):
    """Tagged failure. `code` is a stable machine-readable tag."""

    code: str
    message: str
    details: dict[str, Any] = field(default_factory=dict)

    def __str__(self) -> str:  # pragma: no cover
        return f"{self.code}: {self.message}"


def ok(data: dict[str, Any], evidence: Evidence | None = None) -> dict[str, Any]:
    return {
        "ok": True,
        "data": data,
        "evidence": asdict(evidence or Evidence()),
    }


def fail(err: ToolError | str, evidence: Evidence | None = None,
         code: str = "error") -> dict[str, Any]:
    if isinstance(err, ToolError):
        code, message, details = err.code, err.message, err.details
    else:
        message, details = str(err), {}
    return {
        "ok": False,
        "error": {"code": code, "message": message, **details},
        "evidence": asdict(evidence or Evidence()),
    }
