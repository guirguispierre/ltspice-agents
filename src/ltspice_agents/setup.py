"""Agent registration: `ltspice-agents setup` / `doctor`.

Writes an MCP entry into each supported client's config file — additive,
backed up, shown for approval first. Also installs the bundled SKILL.md where
the client discovers skills. Never installs runtimes or engines.
"""

from __future__ import annotations

import json
import os
import platform
import shutil
import time

PACKAGE_CMD = "ltspice-agents"
MCP_ARGS = ["mcp"]
SKILL_NAME = "ltspice-agents"


def _home() -> str:
    return os.path.expanduser("~")


def _clients() -> dict[str, dict]:
    home = _home()
    sysname = platform.system()
    claude_desktop = {
        "Darwin": os.path.join(home, "Library", "Application Support",
                               "Claude", "claude_desktop_config.json"),
        "Windows": os.path.join(os.environ.get("APPDATA", home),
                                "Claude", "claude_desktop_config.json"),
        "Linux": os.path.join(home, ".config", "Claude",
                              "claude_desktop_config.json"),
    }[sysname]
    return {
        "claude_code": {
            "label": "Claude Code",
            "config": os.path.join(home, ".claude.json"),
            "kind": "json_mcpservers",
            "skill_dir": os.environ.get(
                "CLAUDE_CONFIG_DIR", os.path.join(home, ".claude")) +
                "/skills",
        },
        "claude_desktop": {
            "label": "Claude Desktop",
            "config": claude_desktop,
            "kind": "json_mcpservers",
            "skill_dir": None,
        },
        "cursor": {
            "label": "Cursor",
            "config": os.path.join(home, ".cursor", "mcp.json"),
            "kind": "json_mcpservers",
            "skill_dir": os.path.join(home, ".agents", "skills"),
        },
        "windsurf": {
            "label": "Windsurf",
            "config": os.path.join(home, ".codeium", "windsurf",
                                   "mcp_config.json"),
            "kind": "json_mcpservers",
            "skill_dir": os.path.join(home, ".agents", "skills"),
        },
        "gemini_cli": {
            "label": "Gemini CLI",
            "config": os.path.join(home, ".gemini", "settings.json"),
            "kind": "json_mcpservers",
            "skill_dir": os.path.join(home, ".agents", "skills"),
        },
        "codex": {
            "label": "Codex",
            "config": os.path.join(home, ".codex", "config.toml"),
            "kind": "toml_mcp_servers",
            "skill_dir": os.path.join(home, ".agents", "skills"),
        },
        "vscode": {
            "label": "VS Code",
            "config": os.path.join(home, ".config", "Code", "User",
                                   "mcp.json"),
            "kind": "json_vscode",
            "skill_dir": os.path.join(home, ".agents", "skills"),
        },
        "opencode": {
            "label": "OpenCode",
            "config": os.path.join(home, ".config", "opencode",
                                   "opencode.json"),
            "kind": "json_opencode",
            "skill_dir": os.path.join(home, ".agents", "skills"),
        },
        "devin": {
            "label": "Devin",
            "config": None,
            "kind": "manual",
            "skill_dir": None,
            "manual": "Devin MCP servers are org-managed: add a custom MCP "
                      "server running `ltspice-agents mcp` in Devin's "
                      "integration settings, or keep using the CLI.",
        },
        "zed": {
            "label": "Zed",
            "config": os.path.join(home, ".config", "zed", "settings.json"),
            "kind": "json_zed",
            "skill_dir": os.path.join(home, ".agents", "skills"),
        },
    }


def _entry() -> dict:
    return {"command": PACKAGE_CMD, "args": MCP_ARGS}


def _read_json(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return {}


def _inspect(client_id: str) -> dict:
    c = _clients()[client_id]
    out = {"client": client_id, "label": c["label"], "kind": c["kind"],
           "status": "missing", "config": c["config"], "detail": None}
    if c["kind"] == "manual":
        out.update(status="manual", detail=c["manual"])
        return out
    cfg = c["config"]
    if not cfg or not os.path.isfile(cfg):
        out["detail"] = "config file not found (client may not be installed)"
        return out
    if c["kind"] == "toml_mcp_servers":
        text = open(cfg, encoding="utf-8", errors="replace").read()
        if "[mcp_servers.ltspice-agents]" in text \
                or "[mcp_servers.ltspice_agents]" in text:
            out["status"] = "aligned"
            out["detail"] = "registered"
        return out
    data = _read_json(cfg)
    if not data:
        out["status"] = "invalid"
        out["detail"] = "config file is not valid JSON"
        return out
    entry = None
    if c["kind"] == "json_mcpservers":
        entry = data.get("mcpServers", {}).get("ltspice-agents")
    elif c["kind"] == "json_vscode":
        entry = data.get("servers", {}).get("ltspice-agents") \
            or data.get("mcp", {}).get("servers", {}).get("ltspice-agents")
    elif c["kind"] == "json_opencode":
        entry = data.get("mcp", {}).get("ltspice-agents")
    elif c["kind"] == "json_zed":
        entry = data.get("context_servers", {}).get("ltspice-agents")
    if entry is None:
        out["detail"] = "no ltspice-agents entry in config"
        return out
    want = _entry()
    if entry.get("command") == want["command"] \
            and entry.get("args") == want["args"]:
        out["status"] = "aligned"
        out["detail"] = "registered"
    else:
        out["status"] = "stale"
        out["detail"] = f"entry exists but differs: {entry}"
    return out


def doctor(client: str | None = None) -> dict:
    clients = _clients()
    ids = [client] if client else list(clients)
    results = [_inspect(i) for i in ids if i in clients]
    return {
        "command": PACKAGE_CMD + " mcp",
        "clients": results,
        "engines": None,  # filled by caller to keep this module IO-light
    }


def plan_setup(client_ids: list[str], install_skill: bool = True) -> list[dict]:
    plan = []
    for cid in client_ids:
        c = _clients().get(cid)
        if c is None:
            continue
        if c["kind"] == "manual":
            plan.append({"client": cid, "action": "manual",
                         "detail": c["manual"]})
            continue
        st = _inspect(cid)
        if st["status"] == "aligned":
            plan.append({"client": cid, "action": "none",
                         "detail": "already registered"})
        else:
            plan.append({"client": cid, "action": "write-mcp-entry",
                         "config": c["config"], "kind": c["kind"],
                         "entry": _entry(),
                         "backup": c["config"] + f".bak-{int(time.time())}"
                         if os.path.isfile(c["config"] or "") else None})
        if install_skill and c.get("skill_dir"):
            plan.append({"client": cid, "action": "install-skill",
                         "dest": os.path.join(c["skill_dir"], SKILL_NAME,
                                              "SKILL.md")})
    return plan


def _write_json_entry(cfg: str, kind: str) -> None:
    data = _read_json(cfg)
    if kind == "json_mcpservers":
        data.setdefault("mcpServers", {})["ltspice-agents"] = _entry()
    elif kind == "json_vscode":
        data.setdefault("servers", {})["ltspice-agents"] = _entry()
    elif kind == "json_opencode":
        data.setdefault("mcp", {})["ltspice-agents"] = {
            "type": "local", "command": [PACKAGE_CMD, *MCP_ARGS],
            "enabled": True}
    elif kind == "json_zed":
        data.setdefault("context_servers", {})["ltspice-agents"] = {
            "command": {"path": PACKAGE_CMD, "args": MCP_ARGS}}
    os.makedirs(os.path.dirname(cfg), exist_ok=True)
    with open(cfg, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")


def _write_toml_entry(cfg: str) -> None:
    text = ""
    if os.path.isfile(cfg):
        text = open(cfg, encoding="utf-8").read()
    if "[mcp_servers.ltspice-agents]" in text:
        return
    block = ('\n[mcp_servers.ltspice-agents]\n'
             f'command = "{PACKAGE_CMD}"\n'
             f'args = {json.dumps(MCP_ARGS)}\n')
    os.makedirs(os.path.dirname(cfg), exist_ok=True)
    with open(cfg, "a", encoding="utf-8") as f:
        f.write(block)


def _skill_bytes() -> bytes | None:
    try:
        from importlib.resources import files
        resource = files("ltspice_agents").joinpath("skill/SKILL.md")
        if resource.is_file():
            return resource.read_bytes()
    except (ImportError, ModuleNotFoundError, AttributeError, OSError):
        pass
    return None


def apply_setup(client_ids: list[str], install_skill: bool = True) -> list[dict]:
    done = []
    for cid in client_ids:
        c = _clients().get(cid)
        if c is None or c["kind"] == "manual":
            done.append({"client": cid, "applied": False,
                         "detail": "manual registration — see doctor"})
            continue
        cfg = c["config"]
        if _inspect(cid)["status"] != "aligned":
            if os.path.isfile(cfg or ""):
                bak = cfg + f".bak-{int(time.time())}"
                shutil.copy2(cfg, bak)
            try:
                if c["kind"] == "toml_mcp_servers":
                    _write_toml_entry(cfg)
                else:
                    _write_json_entry(cfg, c["kind"])
                done.append({"client": cid, "applied": True,
                             "detail": f"wrote MCP entry to {cfg}"})
            except OSError as e:
                done.append({"client": cid, "applied": False,
                             "detail": str(e)})
        else:
            done.append({"client": cid, "applied": False,
                         "detail": "already aligned"})
        if install_skill and c.get("skill_dir"):
            skill = _skill_bytes()
            if skill is not None:
                dest_dir = os.path.join(c["skill_dir"], SKILL_NAME)
                os.makedirs(dest_dir, exist_ok=True)
                dest = os.path.join(dest_dir, "SKILL.md")
                current = None
                if os.path.isfile(dest):
                    with open(dest, "rb") as f:
                        current = f.read()
                if current != skill:
                    if os.path.isfile(dest):
                        shutil.copy2(dest, dest + f".bak-{int(time.time())}")
                    with open(dest, "wb") as f:
                        f.write(skill)
                    done.append({"client": cid, "applied": True,
                                 "detail": f"installed skill → {dest}"})
    return done
