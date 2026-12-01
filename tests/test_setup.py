from ltspice_agents.setup import _skill_bytes, apply_setup, plan_setup


def test_bundled_skill_is_packaged():
    skill = _skill_bytes()
    assert skill is not None
    text = skill.decode("utf-8")
    assert "name: ltspice-agents" in text
    assert "simulate_netlist" in text


def test_apply_setup_installs_and_refreshes_skill(tmp_path, monkeypatch):
    skill_dir = tmp_path / "skills"
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(
        "ltspice_agents.setup._clients",
        lambda: {
            "cursor": {
                "label": "Cursor",
                "config": str(tmp_path / ".cursor" / "mcp.json"),
                "kind": "json_mcpservers",
                "skill_dir": str(skill_dir),
            }
        },
    )

    done = apply_setup(["cursor"], install_skill=True)
    dest = skill_dir / "ltspice-agents" / "SKILL.md"
    assert dest.is_file()
    assert any("installed skill" in item.get("detail", "") for item in done)

    dest.write_text("stale skill", encoding="utf-8")
    done = apply_setup(["cursor"], install_skill=True)
    assert dest.read_text(encoding="utf-8") != "stale skill"
    assert any("installed skill" in item.get("detail", "") for item in done)
    assert list((skill_dir / "ltspice-agents").glob("SKILL.md.bak-*"))


def test_plan_setup_mentions_packaged_skill(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    cfg = tmp_path / ".cursor" / "mcp.json"
    cfg.parent.mkdir()
    cfg.write_text("{}", encoding="utf-8")
    plan = plan_setup(["cursor"], install_skill=True)
    assert any(item["action"] == "install-skill" for item in plan)
    assert any(item["action"] == "write-mcp-entry" for item in plan)
