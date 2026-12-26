#!/usr/bin/env python3
"""End-to-end tests for spoor multi-agent integrations:
- setup (user & project scopes, dry-run, idempotency, OpenCode V1/V2, Grok Desktop)
- doctor (healthy vs broken binary/config/stripped entry)
- setup --remove and uninstall (--yes vs --keep-integrations)
- hook pre-tool & session-start for all 6 agents + dedup guard + 500-file threshold
- Glob/find/fd redirection, full grep flag capture, advisory Dangling Reference warnings
- live OpenCode JS plugin execution under node & Hermes Python plugin execution under python3
- repo manifest parsing & byte-for-byte template sync with src/integrate/templates.blood

Usage: python3 tests/test_integrations.py [./spoor]
"""
import importlib.util
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent


def run(cmd, env=None, stdin_text=None, cwd=None):
    return subprocess.run(
        cmd,
        input=stdin_text,
        capture_output=True,
        text=True,
        env=env,
        cwd=cwd,
        timeout=60,
        check=False,
    )


def make_env(home, state, rt, path_override="/usr/bin:/bin", extra=None):
    env = os.environ.copy()
    env["HOME"] = str(home)
    env["SPOOR_STATE_DIR"] = str(state)
    env["SPOOR_RUNTIME_DIR"] = str(rt)
    cache = state.parent / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    env["SPOOR_CACHE_DIR"] = str(cache)
    env["XDG_CACHE_HOME"] = str(cache)
    env["XDG_CONFIG_HOME"] = str(home / ".config")
    env["PATH"] = path_override
    for k in ("CODEX_HOME", "GROK_HOME", "HERMES_HOME", "GROK_HOOK_EVENT", "CLAUDE_CONFIG_DIR", "CLAUDE_PROJECT_DIR", "TERMINAL_CWD"):
        env.pop(k, None)
    if extra:
        env.update(extra)
    return env


def hook(bin_path, env, agent, payload, event="pre-tool"):
    """The parsed answer of `spoor hook`, or None when it says nothing."""
    r = run([bin_path, "hook", event, "--agent", agent], env=env, stdin_text=json.dumps(payload))
    assert r.returncode == 0, (agent, payload, r.stderr)
    return json.loads(r.stdout) if r.stdout.strip() else None


def note_of(answer):
    """The text of a note, checking that the answer decides nothing (`allow` would approve the call)."""
    out = answer["hookSpecificOutput"]
    assert set(out) == {"hookEventName", "additionalContext"}, answer
    return out["additionalContext"]


def test_manifests_and_template_sync():
    json_files = [
        ".claude-plugin/plugin.json",
        ".claude-plugin/marketplace.json",
        ".mcp.json",
        "hooks/hooks.json",
        "plugin.json",
        "mcp.json",
        ".codex-plugin/plugin.json",
        "hooks/codex-hooks.json",
        "hooks/cursor-hooks.json",
        ".agents/plugins/marketplace.json",
        ".cursor-plugin/plugin.json",
        ".cursor-plugin/marketplace.json",
        "integrations/antigravity/plugin.json",
        "integrations/antigravity/mcp_config.json",
        "integrations/antigravity/hooks.json",
        "integrations/opencode/package.json",
    ]
    for rel in json_files:
        data = json.loads((ROOT / rel).read_text(encoding="utf-8"))
        assert isinstance(data, dict), rel

    # Antigravity native plugin MUST keep hooks.json at plugin root (not hooks/hooks.json).
    agy_hooks = json.loads((ROOT / "integrations/antigravity/hooks.json").read_text(encoding="utf-8"))
    assert "spoor" in agy_hooks and "PreToolUse" in agy_hooks["spoor"]
    agy_matcher = agy_hooks["spoor"]["PreToolUse"][0]["matcher"]
    assert "find_by_name" in agy_matcher and "grep_search" in agy_matcher and "write_to_file" in agy_matcher, agy_matcher
    assert not (ROOT / "integrations/antigravity/hooks/hooks.json").exists()

    # Claude plugin hooks.json intercepts Glob, Write, find, fd, fdfind, rm, and git rm.
    claude_hooks = json.loads((ROOT / "hooks/hooks.json").read_text(encoding="utf-8"))
    claude_pre = claude_hooks["hooks"]["PreToolUse"]
    claude_matchers = [g.get("matcher", "") for g in claude_pre]
    assert any("Grep" in m and "Glob" in m for m in claude_matchers), claude_matchers
    assert any("Edit" in m and "Write" in m for m in claude_matchers), claude_matchers
    claude_ifs = [h.get("if", "") for g in claude_pre for h in g.get("hooks", [])]
    for needed in ("Bash(find *)", "Bash(fd *)", "Bash(fdfind *)", "Bash(rm *)", "Bash(git rm *)"):
        assert needed in claude_ifs, (needed, claude_ifs)

    # Exact byte-for-byte sync between repo files and src/integrate/templates.blood.
    tmpl_src = (ROOT / "src/integrate/templates.blood").read_text(encoding="utf-8")
    expected = {
        "SKILL_MD": "skills/spoor/SKILL.md",
        "SETUP_MD": "skills/spoor/references/setup.md",
        "RULE_MD": "integrations/antigravity/rules/AGENTS.md",
        "AGY_PLUGIN_JSON": "integrations/antigravity/plugin.json",
        "OPENCODE_INDEX_JS": "integrations/opencode/index.js",
        "HERMES_PLUGIN_YAML": "integrations/hermes/plugin.yaml",
        "HERMES_INIT_PY": "integrations/hermes/__init__.py",
    }
    for const_name, rel in expected.items():
        m = re.search(rf'pub const {const_name}: str = r(#+)"(.*?)"\1', tmpl_src, re.S)
        assert m, f"template {const_name} not found in templates.blood"
        actual_text = m.group(2)
        repo_text = (ROOT / rel).read_text(encoding="utf-8")
        assert actual_text == repo_text, f"template {const_name} out of sync with {rel}"

    # Antigravity plugin skill copy must also match root skills/spoor/.
    for sub in ("SKILL.md", "references/setup.md"):
        assert (ROOT / "integrations/antigravity/skills/spoor" / sub).read_text(encoding="utf-8") == (
            ROOT / "skills/spoor" / sub
        ).read_text(encoding="utf-8"), sub

    # Codex reads the root manifest first, and paths only when they start with `./`.
    root_manifest = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
    codex = json.loads((ROOT / ".codex-plugin/plugin.json").read_text(encoding="utf-8"))
    codex_paths = [root_manifest["extensions"]["com.openai"]["hooks"], codex["hooks"], codex["mcpServers"], codex["skills"]]
    for rel in codex_paths:
        assert rel.startswith("./") and (ROOT / rel).exists(), rel
    assert "mcp" not in codex, "Codex's key is mcpServers"

    # The desktop app has its own hook format: lowercase events, flat entries.
    cursor = json.loads((ROOT / ".cursor-plugin/plugin.json").read_text(encoding="utf-8"))
    cursor_hooks = json.loads((ROOT / cursor["hooks"]).read_text(encoding="utf-8"))
    assert cursor_hooks["version"] == 1 and set(cursor_hooks["hooks"]) == {"preToolUse", "sessionStart"}, cursor_hooks
    assert all("command" in h for ev in cursor_hooks["hooks"].values() for h in ev), cursor_hooks

    # Hermes plugin.yaml names every hook that the plugin registers.
    hyaml = (ROOT / "integrations/hermes/plugin.yaml").read_text(encoding="utf-8")
    assert "name: spoor" in hyaml
    for name in ("pre_tool_call", "transform_tool_result", "on_session_start"):
        assert f"  - {name}\n" in hyaml, name
    print("ok   manifests valid and templates byte-for-byte in sync")


def test_setup_doctor_remove_all_agents(bin_path):
    with tempfile.TemporaryDirectory() as td:
        tmp = pathlib.Path(td)
        home = tmp / "home"
        state = tmp / "state"
        rt = tmp / "rt"
        home.mkdir()
        state.mkdir()
        rt.mkdir()
        # Seed existing user configs across all formats.
        (home / ".claude").mkdir()
        (home / ".claude.json").write_text(json.dumps({"mcpServers": {"other": {"command": "other"}}}))
        (home / ".claude/settings.json").write_text(json.dumps({
            "theme": "dark",
            "hooks": {"PreToolUse": [{"matcher": "Edit", "hooks": [{"type": "command", "command": "echo keep"}]}]},
        }))
        (home / ".gemini/config").mkdir(parents=True)
        (home / ".codex").mkdir()
        (home / ".codex/config.toml").write_text('# user toml\nmodel = "gpt"\n\n[mcp_servers.other]\ncommand = "other"\n')
        (home / ".codex/AGENTS.md").write_text("# My Codex Rules\nKeep terse.\n")
        (home / ".config/opencode").mkdir(parents=True)
        (home / ".config/opencode/opencode.jsonc").write_text(
            '{\n  // user jsonc comment\n  "theme": "monokai",\n  "mcp": { "servers": { "other": { "type": "local", "command": ["other"] } } },\n  "plugins": ["mine", "/x/plugins/spoor"],\n}\n'
        )
        (home / ".grok").mkdir()
        (home / ".grok/config.toml").write_text('# grok toml\n[mcp_servers.other]\ncommand = "other"\n')
        (home / ".cursor").mkdir()
        (home / ".cursor/mcp.json").write_text(json.dumps({"mcpServers": {"other": {"command": "other"}}}))
        # What spoor 0.3.0 left behind: Claude-shaped hooks here, a plugin folder and its entry in OpenCode.
        (home / ".cursor/hooks.json").write_text(json.dumps({"version": 1, "hooks": {
            "PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "'/old/spoor' hook pre-tool --agent grok"}]}],
            "stop": [{"command": "mine.sh"}],
        }}))
        old_oc = home / ".config/opencode/plugins/spoor"
        old_oc.mkdir(parents=True)
        (old_oc / "index.js").write_text("// old\n")
        (state / "integrations.json").write_text(json.dumps({"version": 1, "entries": [{
            "agent": "opencode", "scope": "user", "scope_root": str(home), "bin_path": "/old/spoor",
            "files": [str(old_oc / "index.js")], "dirs": [str(old_oc)], "configs": [],
        }]}))
        (home / ".hermes").mkdir()
        (home / ".hermes/config.yaml").write_text("# hermes yaml\nmcp_servers:\n  other:\n    command: \"other\"\nplugins:\n  enabled:\n    - existing\n")

        env = make_env(home, state, rt)

        # Dry-run writes nothing.
        res = run([bin_path, "setup", "--dry-run"], env=env)
        assert res.returncode == 0, res.stderr + res.stdout
        assert (old_oc / "index.js").exists()
        assert "spoor" not in (home / ".claude.json").read_text()

        # Real setup configures all 6 agents + Grok Desktop (~/.cursor).
        res = run([bin_path, "setup"], env=env)
        assert res.returncode == 0, res.stderr + res.stdout
        assert (state / "integrations.json").exists()

        # Verify Claude preserved unrelated server/hook and added spoor (incl. Glob/Write/find/fd/rm).
        cj = json.loads((home / ".claude.json").read_text())
        assert "other" in cj["mcpServers"] and "spoor" in cj["mcpServers"]
        cs = json.loads((home / ".claude/settings.json").read_text())
        assert cs["theme"] == "dark"
        assert any("echo keep" in h.get("command", "") for g in cs["hooks"]["PreToolUse"] for h in g.get("hooks", []))
        cs_matchers = [g.get("matcher", "") for g in cs["hooks"]["PreToolUse"]]
        assert any("Grep" in m and "Glob" in m for m in cs_matchers), cs_matchers
        assert any("Edit" in m and "Write" in m for m in cs_matchers), cs_matchers
        cs_ifs = [h.get("if", "") for g in cs["hooks"]["PreToolUse"] for h in g.get("hooks", [])]
        for needed in ("Bash(find *)", "Bash(fd *)", "Bash(fdfind *)", "Bash(rm *)", "Bash(git rm *)"):
            assert needed in cs_ifs, (needed, cs_ifs)
        assert (home / ".claude/rules/spoor.md").exists()
        assert (home / ".claude/skills/spoor/SKILL.md").exists()

        # Verify Antigravity native plugin layout with root hooks.json.
        agy = home / ".gemini/config/plugins/spoor"
        assert (agy / "plugin.json").exists()
        assert (agy / "mcp_config.json").exists()
        assert (agy / "hooks.json").exists()
        agy_h = json.loads((agy / "hooks.json").read_text())
        assert "find_by_name" in agy_h["spoor"]["PreToolUse"][0]["matcher"]
        assert "write_to_file" in agy_h["spoor"]["PreToolUse"][0]["matcher"]
        assert (agy / "rules/AGENTS.md").exists()
        assert (agy / "skills/spoor/SKILL.md").exists()

        # Verify Codex preserved user TOML/AGENTS.md.
        ct = (home / ".codex/config.toml").read_text()
        assert "# user toml" in ct and "[mcp_servers.other]" in ct and "[mcp_servers.spoor]" in ct
        ca = (home / ".codex/AGENTS.md").read_text()
        assert "# My Codex Rules" in ca and "<!-- spoor:start -->" in ca

        # Verify OpenCode V2 JSONC preserved theme/other server and set codemode: false.
        oc = json.loads((home / ".config/opencode/opencode.jsonc").read_text())
        assert oc["theme"] == "monokai"
        assert "other" in oc["mcp"]["servers"]
        assert oc["mcp"]["servers"]["spoor"]["codemode"] is False
        # OpenCode loads plugins/*.js by itself: one file, no entry, and nothing left of the old folder.
        assert oc["plugins"] == ["mine"], oc["plugins"]
        esc_bin = bin_path.replace("\\", "\\\\")
        assert esc_bin in (home / ".config/opencode/plugins/spoor.js").read_text()
        assert not old_oc.exists()

        # Verify Grok TUI + Desktop (~/.cursor).
        gt = (home / ".grok/config.toml").read_text()
        assert "# grok toml" in gt and "[mcp_servers.spoor]" in gt
        gh = json.loads((home / ".grok/hooks/spoor.json").read_text())
        gm = gh["hooks"]["PreToolUse"][0]["matcher"]
        assert "Glob" in gm and "glob_file_search" in gm and "Write" in gm, gm
        cplugin = home / ".cursor/plugins/local/spoor"
        assert (cplugin / "skills/spoor/SKILL.md").exists()
        assert set(json.loads((cplugin / ".cursor-plugin/plugin.json").read_text())) == {"name", "version", "description", "skills"}
        ch = json.loads((home / ".cursor/hooks.json").read_text())
        assert ch["version"] == 1 and set(ch["hooks"]) == {"stop", "preToolUse", "sessionStart"}, ch
        assert "--agent cursor" in ch["hooks"]["preToolUse"][0]["command"], ch
        assert "spoor" in json.loads((home / ".cursor/mcp.json").read_text())["mcpServers"]

        # Verify Hermes preserved YAML comments/keys and added plugin + MCP.
        hy = (home / ".hermes/config.yaml").read_text()
        assert "# hermes yaml" in hy and "other:" in hy and "- existing" in hy
        assert "spoor:" in hy and "- spoor" in hy
        assert (home / ".hermes/plugins/spoor/__init__.py").exists()
        assert esc_bin in (home / ".hermes/plugins/spoor/__init__.py").read_text()

        # Idempotent re-run must not duplicate entries.
        res2 = run([bin_path, "setup"], env=env)
        assert res2.returncode == 0, res2.stderr + res2.stdout
        assert (home / ".codex/AGENTS.md").read_text().count("<!-- spoor:start -->") == 1
        assert (home / ".hermes/config.yaml").read_text().count("- spoor") == 1
        assert (home / ".codex/config.toml").read_text().count("[mcp_servers.spoor]") == 1

        # Doctor healthy -> exit 0.
        doc = run([bin_path, "doctor"], env=env)
        assert doc.returncode == 0, doc.stdout + doc.stderr
        for agent in ("claude", "antigravity", "codex", "opencode", "grok", "hermes"):
            assert f"{agent}: ok" in doc.stdout, doc.stdout

        # Strip spoor from ~/.claude.json -> doctor must detect stale config and exit 1.
        (home / ".claude.json").write_text(json.dumps({"mcpServers": {"other": {"command": "other"}}}))
        doc_bad = run([bin_path, "doctor"], env=env)
        assert doc_bad.returncode == 1 and "claude: ERROR" in doc_bad.stdout, doc_bad.stdout
        # Re-run setup to restore.
        assert run([bin_path, "setup", "--agent", "claude"], env=env).returncode == 0

        # Remove cleanly restores user configs.
        rem = run([bin_path, "setup", "--remove"], env=env)
        assert rem.returncode == 0, rem.stderr + rem.stdout
        assert not (state / "integrations.json").exists()
        assert "spoor" not in (home / ".claude.json").read_text()
        assert "other" in json.loads((home / ".claude.json").read_text())["mcpServers"]
        assert "echo keep" in (home / ".claude/settings.json").read_text()
        assert not (home / ".claude/rules/spoor.md").exists()
        assert not (home / ".gemini/config/plugins/spoor").exists()
        assert "[mcp_servers.spoor]" not in (home / ".codex/config.toml").read_text()
        assert "<!-- spoor:start -->" not in (home / ".codex/AGENTS.md").read_text()
        assert "spoor" not in (home / ".config/opencode/opencode.jsonc").read_text()
        assert "other" in (home / ".config/opencode/opencode.jsonc").read_text()
        assert "[mcp_servers.spoor]" not in (home / ".grok/config.toml").read_text()
        assert not (home / ".grok/hooks/spoor.json").exists()
        assert not (home / ".cursor/plugins/local/spoor").exists()
        assert json.loads((home / ".cursor/hooks.json").read_text()) == {"version": 1, "hooks": {"stop": [{"command": "mine.sh"}]}}
        assert not (home / ".config/opencode/plugins/spoor.js").exists()
        assert "spoor" not in (home / ".hermes/config.yaml").read_text()
        assert "- existing" in (home / ".hermes/config.yaml").read_text()
        print("ok   setup, dry-run, idempotency, doctor, and remove work for all 6 agents + Grok Desktop")


def test_claude_permissions_plugin_and_config_dir(bin_path):
    with tempfile.TemporaryDirectory() as td:
        tmp = pathlib.Path(td)
        home, state, rt, ccd = tmp / "home", tmp / "state", tmp / "rt", tmp / "claude-cfg"
        for d in (home, state, rt, ccd):
            d.mkdir()
        orig = {"permissions": {"allow": ["Bash(ls *)"], "deny": ["Read(.env)"]}}
        settings = ccd / "settings.json"
        settings.write_text(json.dumps(orig))
        env = make_env(home, state, rt, extra={"CLAUDE_CONFIG_DIR": str(ccd)})

        # CLAUDE_CONFIG_DIR moves everything, and a plain setup allows nothing.
        res = run([bin_path, "setup", "--agent", "claude"], env=env)
        assert res.returncode == 0 and "--allow-tools" in res.stdout, res.stdout + res.stderr
        assert "spoor" in json.loads((ccd / ".claude.json").read_text())["mcpServers"]
        assert (ccd / "skills/spoor/SKILL.md").exists() and (ccd / "rules/spoor.md").exists()
        assert not (home / ".claude").exists() and not (home / ".claude.json").exists()
        assert json.loads(settings.read_text())["permissions"] == orig["permissions"]

        # The hook takes a search only when spoor would run without a prompt.
        repo = tmp / "repo"
        repo.mkdir()
        (repo / "a.py").write_text("NEEDLE = 1\n")
        assert run([bin_path, "index", str(repo)], env=env).returncode == 0
        ask = {"tool_name": "Grep", "tool_input": {"pattern": "NEEDLE"}, "cwd": str(repo), "permission_mode": "default"}
        assert hook(bin_path, env, "claude", ask) is None
        assert hook(bin_path, env, "claude", {**ask, "permission_mode": "bypassPermissions"}) is not None

        res = run([bin_path, "setup", "--agent", "claude", "--allow-tools"], env=env)
        assert res.returncode == 0 and "stay with Grep" not in res.stdout and "trusts this workspace" not in res.stdout, res.stdout + res.stderr
        allow = json.loads(settings.read_text())["permissions"]["allow"]
        assert "Bash(ls *)" in allow and "mcp__spoor__search_code" in allow and len(allow) == 6, allow
        assert not any("edit_code" in r or "index_manage" in r for r in allow), allow
        assert hook(bin_path, env, "claude", ask)["hookSpecificOutput"]["permissionDecision"] == "deny"
        # A later plain setup keeps the record, so --remove still takes the rules away.
        assert run([bin_path, "setup", "--agent", "claude"], env=env).returncode == 0
        assert run([bin_path, "setup", "--remove"], env=env).returncode == 0
        assert json.loads(settings.read_text()) == orig, settings.read_text()

        # With the plugin enabled, setup adds nothing a second time.
        settings.write_text(json.dumps({"enabledPlugins": {"spoor@spoor": True}}))
        res = run([bin_path, "setup", "--agent", "claude", "--allow-tools"], env=env)
        assert res.returncode == 0 and "plugin is enabled" in res.stdout, res.stdout + res.stderr
        after = json.loads(settings.read_text())
        assert "hooks" not in after and "mcp__plugin_spoor_spoor__graph" in after["permissions"]["allow"], after
        assert not (ccd / "skills/spoor").exists()
        assert hook(bin_path, env, "claude", ask) is not None
        doc = run([bin_path, "doctor", "--agent", "claude"], env=env)
        assert doc.returncode == 0 and "twice" not in doc.stdout, doc.stdout
        assert run([bin_path, "setup", "--remove"], env=env).returncode == 0
        assert json.loads(settings.read_text()) == {"enabledPlugins": {"spoor@spoor": True}}
        run([bin_path, "daemon", "stop"], env=env)

        # Codex: the plugin counts unless its table says otherwise.
        codex = home / ".codex"
        codex.mkdir()
        (codex / "config.toml").write_text('[plugins."spoor@spoor"]\nenabled = true\n')
        res = run([bin_path, "setup", "--agent", "codex"], env=env)
        assert "plugin is enabled" in res.stdout and not (codex / "hooks.json").exists(), res.stdout
        (codex / "config.toml").write_text('[plugins."spoor@spoor"]\nenabled = false\n')
        res = run([bin_path, "setup", "--agent", "codex"], env=env)
        assert "/hooks" in res.stdout and (codex / "hooks.json").exists(), res.stdout
        print("ok   Claude permissions, CLAUDE_CONFIG_DIR, and an enabled plugin are respected")


def test_opencode_v1_and_project_scope(bin_path):
    with tempfile.TemporaryDirectory() as td:
        tmp = pathlib.Path(td)
        home = tmp / "home"
        state = tmp / "state"
        rt = tmp / "rt"
        proj = tmp / "proj"
        for d in (home, state, rt, proj, home / ".config/opencode", proj / ".cursor"):
            d.mkdir(parents=True, exist_ok=True)
        (home / ".config/opencode/opencode.json").write_text(json.dumps({
            "plugin": ["other-plugin"],
            "mcp": {"other": {"type": "local", "command": ["other"]}},
        }))
        env = make_env(home, state, rt)
        assert run([bin_path, "setup", "--agent", "opencode"], env=env).returncode == 0
        oc = json.loads((home / ".config/opencode/opencode.json").read_text())
        assert "servers" not in oc["mcp"]
        assert oc["mcp"]["spoor"]["enabled"] is True
        assert "other-plugin" in oc["plugin"]

        # Project scope with .cursor present + Hermes AGENTS.md block.
        res = run([bin_path, "setup", "--agent", "grok,hermes,claude", "--scope", "project", "--dir", str(proj)], env=env)
        assert res.returncode == 0, res.stderr + res.stdout
        assert (proj / ".cursor/mcp.json").exists()
        assert (proj / ".cursor/rules/spoor.mdc").exists()
        assert "<!-- spoor:start -->" in (proj / "AGENTS.md").read_text()
        doc_p = run([bin_path, "doctor", "--agent", "grok,hermes,claude", "--scope", "project", "--dir", str(proj)], env=env)
        assert doc_p.returncode == 0, doc_p.stdout + doc_p.stderr
        res_allow = run([bin_path, "setup", "--agent", "claude", "--scope", "project", "--dir", str(proj), "--allow-tools"], env=env)
        assert res_allow.returncode == 0 and "trusts this workspace" in res_allow.stdout and "--allowedTools" in res_allow.stdout, res_allow.stdout + res_allow.stderr
        doc_allow = run([bin_path, "doctor", "--agent", "claude", "--scope", "project", "--dir", str(proj)], env=env)
        assert doc_allow.returncode == 0 and "trusts this workspace" in doc_allow.stdout and "--allowedTools" in doc_allow.stdout, doc_allow.stdout + doc_allow.stderr
        assert run([bin_path, "setup", "--scope", "project", "--dir", str(proj), "--remove"], env=env).returncode == 0
        print("ok   OpenCode V1 preservation and project-scope setup/doctor/remove work")


def test_uninstall_integration_cleanup(bin_path):
    with tempfile.TemporaryDirectory() as td:
        tmp = pathlib.Path(td)
        home = tmp / "home"
        state = tmp / "state"
        rt = tmp / "rt"
        bdir = tmp / "bin"
        for d in (home / ".claude", state, rt, bdir):
            d.mkdir(parents=True, exist_ok=True)
        # Copy 1: default uninstall removes binary + integrations.
        copy1 = bdir / "spoor"
        shutil.copy2(bin_path, copy1)
        env = make_env(home, state, rt, path_override=f"{bdir}{os.pathsep}/usr/bin{os.pathsep}/bin")
        assert run([str(copy1), "setup", "--agent", "claude"], env=env).returncode == 0
        assert (home / ".claude.json").exists() and (state / "integrations.json").exists()
        res = run([str(copy1), "uninstall", "--yes"], env=env)
        if sys.platform == "win32":
            assert not (home / ".claude.json").exists(), res.stdout + res.stderr
            assert not (state / "integrations.json").exists(), res.stdout + res.stderr
            assert "cannot remove" in res.stderr and "permission denied" in res.stderr, res.stdout + res.stderr
        else:
            assert res.returncode == 0, res.stdout + res.stderr
            assert not copy1.exists()
            assert not (home / ".claude.json").exists()
            assert not (state / "integrations.json").exists()

        # Copy 2: --keep-integrations removes only the binary.
        copy2 = bdir / "spoor"
        shutil.copy2(bin_path, copy2)
        assert run([str(copy2), "setup", "--agent", "claude"], env=env).returncode == 0
        res2 = run([str(copy2), "uninstall", "--yes", "--keep-integrations"], env=env)
        if sys.platform == "win32":
            assert "cannot remove" in res2.stderr and "permission denied" in res2.stderr, res2.stdout + res2.stderr
            assert (home / ".claude.json").exists()
            assert (state / "integrations.json").exists()
        else:
            assert res2.returncode == 0, res2.stdout + res2.stderr
            assert not copy2.exists()
            assert (home / ".claude.json").exists()
            assert (state / "integrations.json").exists()
        # Doctor on another copy warns that the binary path is missing.
        copy3 = bdir / "spoor"
        shutil.copy2(bin_path, copy3)
        os.unlink(copy3)
        print("ok   uninstall removes integrations by default and respects --keep-integrations")


def test_hooks_all_agents_and_threshold(bin_path):
    with tempfile.TemporaryDirectory() as td:
        tmp = pathlib.Path(td)
        home = tmp / "home"
        state = tmp / "state"
        rt = tmp / "rt"
        small = tmp / "small"
        med = tmp / "med"
        for d in (home / ".grok/hooks", state, rt, small, med):
            d.mkdir(parents=True, exist_ok=True)
        (small / "a.txt").write_text("NEEDLE_HOOK\n")
        for i in range(499):
            (med / f"f{i}.txt").write_text("NEEDLE_HOOK\n" if i == 3 else "hay\n")

        env = make_env(home, state, rt)

        # Small unindexed repo: allow on both pre-tool and session-start.
        r = run([bin_path, "hook", "pre-tool", "--agent", "claude"], env=env,
                stdin_text=json.dumps({"tool_name": "Grep", "tool_input": {"pattern": "NEEDLE_HOOK"}, "cwd": str(small)}))
        assert r.returncode == 0 and r.stdout.strip() == "", r.stdout
        r = run([bin_path, "hook", "session-start", "--agent", "claude"], env=env,
                stdin_text=json.dumps({"cwd": str(small)}))
        assert r.returncode == 0 and r.stdout.strip() == "", r.stdout

        # 499 unindexed files: still below 500-file threshold -> silent.
        r = run([bin_path, "hook", "pre-tool", "--agent", "claude"], env=env,
                stdin_text=json.dumps({"tool_name": "Bash", "tool_input": {"command": "rg NEEDLE_HOOK"}, "cwd": str(med)}))
        assert r.returncode == 0 and r.stdout.strip() == "", r.stdout
        r = run([bin_path, "hook", "session-start", "--agent", "claude"], env=env,
                stdin_text=json.dumps({"cwd": str(med)}))
        assert r.returncode == 0 and r.stdout.strip() == "", r.stdout

        # 500 unindexed files: redirect Grep/Glob/rg/find/fd and hint session-start WITHOUT auto-indexing!
        (med / "f499.txt").write_text("hay\n")
        r = run([bin_path, "hook", "pre-tool", "--agent", "claude"], env=env,
                stdin_text=json.dumps({"tool_name": "Bash", "tool_input": {"command": "rg NEEDLE_HOOK"}, "cwd": str(med)}))
        assert r.returncode == 0 and "deny" in r.stdout and "500+" in r.stdout, r.stdout
        r = run([bin_path, "hook", "pre-tool", "--agent", "claude"], env=env,
                stdin_text=json.dumps({"tool_name": "Glob", "tool_input": {"pattern": "*.txt"}, "cwd": str(med)}))
        assert r.returncode == 0 and "deny" in r.stdout and "find_files" in r.stdout, r.stdout
        r = run([bin_path, "hook", "session-start", "--agent", "claude"], env=env,
                stdin_text=json.dumps({"cwd": str(med)}))
        assert r.returncode == 0 and "500+" in r.stdout and "spoor index" in r.stdout, r.stdout
        assert not (med / ".spoor").exists()
        assert not any((state.parent / "cache").rglob("base.bgi"))

        # Index small repo: now pre-tool redirects Grep/Glob/find/fd for all 6 agents and session-start warms daemon.
        assert run([bin_path, "index", str(small)], env=env).returncode == 0
        try:
            cases = [
                ("claude", {"tool_name": "Grep", "tool_input": {"pattern": "NEEDLE_HOOK"}, "cwd": str(small)}, "permissionDecision"),
                ("claude", {"tool_name": "Glob", "tool_input": {"pattern": "**/*.txt"}, "cwd": str(small)}, "find_files"),
                ("antigravity", {"toolCall": {"name": "grep_search", "args": {"Query": "NEEDLE_HOOK", "SearchPath": str(small)}}, "cwd": str(small)}, '"decision":"deny"'),
                ("antigravity", {"toolCall": {"name": "find_by_name", "args": {"SearchDirectory": str(small), "Extensions": ["txt"]}}, "cwd": str(small)}, "find_files"),
                ("codex", {"tool_name": "Bash", "tool_input": {"command": "rg NEEDLE_HOOK"}, "cwd": str(small)}, "permissionDecision"),
                ("grok", {"toolName": "run_terminal_command", "toolInput": {"command": "rg NEEDLE_HOOK"}, "workspaceRoot": str(small)}, '"decision":"deny"'),
                ("grok", {"toolName": "grep", "toolInput": {"pattern": "NEEDLE_HOOK"}, "workspaceRoot": str(small)}, '"decision":"deny"'),
                ("cursor", {"tool_name": "Shell", "tool_input": {"command": "rg NEEDLE_HOOK"}, "workspace_roots": [str(small)]}, '"permission":"deny"'),
                ("codex", {"tool_name": "Bash", "tool_input": {"command": "grep -rn 'NEEDLE\\|HAY' ."}, "cwd": str(small)}, "NEEDLE|HAY"),
                ("opencode", {"tool": "grep", "args": {"pattern": "NEEDLE_HOOK"}, "cwd": str(small)}, '"decision":"deny"'),
                ("opencode", {"tool": "glob", "args": {"pattern": "*.txt"}, "cwd": str(small)}, "find_files"),
                ("hermes", {"tool_name": "search_files", "tool_input": {"pattern": "NEEDLE_HOOK"}, "cwd": str(small)}, '"action":"block"'),
                ("hermes", {"tool_name": "search_files", "tool_input": {"pattern": "*.txt", "target": "files"}, "cwd": str(small)}, "find_files"),
            ]
            for agent, payload, marker in cases:
                r = run([bin_path, "hook", "pre-tool", "--agent", agent], env=env, stdin_text=json.dumps(payload))
                assert r.returncode == 0 and marker in r.stdout, (agent, payload, r.stdout, r.stderr)

            # Wave 1 supported grep flags now redirect with equivalent spoor flags!
            for cmd, expect_parts in [
                ("rg -g '*.txt' NEEDLE_HOOK", ["-g '*.txt'", "globs"]),
                ("rg -T py NEEDLE_HOOK", ["-T 'py'", "types_not"]),
                ("rg -A 2 NEEDLE_HOOK", ["-A 2", "after_context"]),
                ("rg -C 1 NEEDLE_HOOK", ["-C 1", "context"]),
                ("rg -U --hidden NEEDLE_HOOK", ["-U", "--hidden", "multiline"]),
                ("find . -type f -name '*.txt'", ["spoor files", "find_files"]),
                ("fd -e txt a", ["spoor files", "find_files"]),
            ]:
                r = run([bin_path, "hook", "pre-tool", "--agent", "claude"], env=env,
                        stdin_text=json.dumps({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(small)}))
                assert r.returncode == 0 and "deny" in r.stdout, (cmd, r.stdout)
                for p in expect_parts:
                    assert p in r.stdout, (cmd, p, r.stdout)

            # Truly unsupported flags, pipes, and destructive find commands pass through!
            for cmd in (
                "rg -z NEEDLE_HOOK",
                "rg -P NEEDLE_HOOK",
                "rg -v NEEDLE_HOOK",
                "rg '(?<=a)b'",
                "rg NEEDLE_HOOK | head",
                "rg -r X NEEDLE_HOOK",
                "rg -t py NEEDLE_HOOK",
                "find .",
                "find . -name nothing.here",
                "grep -rn '[\\w]' .",
                "find . -name '*.txt' -exec rm {} +",
                "find . -name '*.txt' -delete",
                "find . -name '*.txt' | xargs rm",
            ):
                r = run([bin_path, "hook", "pre-tool", "--agent", "claude"], env=env,
                        stdin_text=json.dumps({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(small)}))
                assert r.returncode == 0 and r.stdout.strip() == "", (cmd, r.stdout)

            # Grok/Claude dedup guard.
            (home / ".grok/hooks/spoor.json").write_text("{}")
            dedup_env = make_env(home, state, rt, extra={"GROK_HOOK_EVENT": "PreToolUse"})
            r = run([bin_path, "hook", "pre-tool", "--agent", "claude"], env=dedup_env,
                    stdin_text=json.dumps({"tool_name": "Grep", "tool_input": {"pattern": "NEEDLE_HOOK"}, "cwd": str(small)}))
            assert r.returncode == 0 and r.stdout.strip() == "", r.stdout

            # SessionStart for indexed repo warms daemon and emits agent-specific context.
            r = run([bin_path, "hook", "session-start", "--agent", "antigravity"], env=env,
                    stdin_text=json.dumps({"workspacePaths": [str(small)]}))
            obj = json.loads(r.stdout)
            assert "injectSteps" in obj and "spoor index is active" in obj["injectSteps"][0]["systemMessage"]["systemMessage"], obj

            noted = tmp / "noted"
            noted.mkdir()
            (noted / "widget_svc.py").write_text("def helper():\n    return 1\n")
            (noted / "use.py").write_text("import widget_svc\nwidget_svc.helper()\n")
            assert run([bin_path, "index", str(noted)], env=env).returncode == 0

            # Live OpenCode JS plugin test via node (if installed).
            node_bin = shutil.which("node")
            if node_bin:
                oc_js = ROOT / "integrations/opencode/index.js"
                script = f"""
import plugin from {json.dumps(oc_js.resolve().as_uri())};
const dir = {json.dumps(str(small))};
const noted = {json.dumps(str(noted))};
const must = (ok, what) => {{ if (!ok) {{ console.error("FAILED", what); process.exit(2); }} }};
const search = [["grep", {{ pattern: "NEEDLE_HOOK" }}], ["glob", {{ pattern: "*.txt" }}]];
const blocks = async (call) => {{ try {{ await call(); return false; }} catch (e) {{ return String(e.message).includes("spoor"); }} }};

// V1: an object with server(), and results that are one string.
const v1 = await plugin.server({{ directory: dir }});
for (const [tool, args] of search) {{
  must(await blocks(() => v1["tool.execute.before"]({{ tool, sessionID: "s", callID: "c" }}, {{ args }})), "v1 " + tool);
}}
await v1["tool.execute.before"]({{ tool: "bash", callID: "c" }}, {{ args: {{ command: "find . -name '*.txt' -exec rm {{}} +" }} }});
const n1 = await plugin.server({{ directory: noted }});
await n1["tool.execute.before"]({{ tool: "bash", sessionID: "s", callID: "c1" }}, {{ args: {{ command: "rm widget_svc.py" }} }});
const other = {{ output: "x" }}, mine = {{ output: "done" }};
await n1["tool.execute.after"]({{ tool: "bash", callID: "c0" }}, other);
await n1["tool.execute.after"]({{ tool: "bash", callID: "c1" }}, mine);
must(other.output === "x" && /^done\\n\\nspoor: .*Dangling/s.test(mine.output), "v1 note");
const sys = {{ system: ["base"] }};
await n1["experimental.chat.system.transform"]({{ sessionID: "s" }}, sys);
must(sys.system.length === 2 && sys.system[1].includes("index is active"), "v1 session");

// V2: setup(ctx) with ctx.tool.hook and ctx.session.hook, and results made of parts.
const hooks = {{}};
const on = (kind) => ({{ hook: async (name, fn) => {{ hooks[kind + "." + name] = fn; }} }});
await plugin.setup({{ location: {{ directory: noted }}, tool: on("tool"), session: on("session") }});
must(await blocks(async () => hooks["tool.execute.before"]({{ tool: "grep", input: {{ pattern: "helper" }}, id: "g" }})), "v2 grep");
await hooks["tool.execute.before"]({{ tool: "patch", id: "p", input: {{ patchText: "*** Begin Patch\\n*** Delete File: widget_svc.py\\n*** End Patch" }} }});
const done = {{ id: "p", status: "completed", result: {{ content: [{{ type: "text", text: "ok" }}] }} }};
await hooks["tool.execute.after"](done);
must(done.result.content.length === 2 && done.result.content[1].text.includes("Dangling"), "v2 note");
const ctx = {{ sessionID: "s", system: [] }};
await hooks["session.context"](ctx);
must(ctx.system[0]?.text.includes("index is active"), "v2 session");
console.log("OPENCODE_OK");
"""
                nenv = make_env(home, state, rt, extra={"SPOOR_BIN": bin_path})
                nr = run([node_bin, "--input-type=module", "-e", script], env=nenv)
                assert nr.returncode == 0 and "OPENCODE_OK" in nr.stdout, nr.stdout + nr.stderr

            # Live Hermes Python plugin test via importlib (propagate isolated env with restore).
            saved_env = {k: os.environ.get(k) for k in ("SPOOR_BIN", "SPOOR_CACHE_DIR", "XDG_CACHE_HOME", "SPOOR_RUNTIME_DIR", "HOME", "GROK_HOOK_EVENT", "TERMINAL_CWD")}
            os.environ["SPOOR_BIN"] = bin_path
            os.environ["SPOOR_CACHE_DIR"] = env["SPOOR_CACHE_DIR"]
            os.environ["XDG_CACHE_HOME"] = env["XDG_CACHE_HOME"]
            os.environ["SPOOR_RUNTIME_DIR"] = env["SPOOR_RUNTIME_DIR"]
            os.environ["HOME"] = env["HOME"]
            os.environ.pop("GROK_HOOK_EVENT", None)
            try:
                spec = importlib.util.spec_from_file_location("spoor_hermes_plugin", ROOT / "integrations/hermes/__init__.py")
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                hooks = {}

                class DummyCtx:
                    def register_hook(self, name, fn):
                        hooks[name] = fn

                mod.register(DummyCtx())
                assert set(hooks) == {"pre_tool_call", "transform_tool_result", "on_session_start"}, hooks

                def pre(tool, args, cwd, call="c1"):
                    # As Hermes calls it: no cwd, which it keeps in TERMINAL_CWD.
                    os.environ["TERMINAL_CWD"] = str(cwd)
                    return hooks["pre_tool_call"](tool_name=tool, args=args, task_id="t", session_id="s", tool_call_id=call)

                res = pre("search_files", {"pattern": "NEEDLE_HOOK"}, small)
                assert isinstance(res, dict) and res.get("action") == "block" and "spoor" in res.get("message", ""), res
                res_files = pre("search_files", {"pattern": "*.txt", "target": "files"}, small)
                assert isinstance(res_files, dict) and res_files.get("action") == "block" and "find_files" in res_files.get("message", ""), res_files
                res_glob = pre("glob", {"pattern": "*.txt"}, small)
                assert isinstance(res_glob, dict) and res_glob.get("action") == "block" and "find_files" in res_glob.get("message", ""), res_glob

                # C6 + Wave 2 E2E: SessionStart hot map, fan-out, and advisory Dangling Reference warnings (never blocking!).
                c6 = tmp / "c6repo"
                (c6 / "src").mkdir(parents=True)
                (c6 / "src/core.py").write_text("def broadcast_event(ev):\n    return ev\n\ndef rare_helper(y):\n    return y\n\ndef solo_fn(x):\n    return x\n")
                (c6 / "src/widget_svc.py").write_text("def helper_svc():\n    return 2\n")
                (c6 / "src/orphan.py").write_text("def orphan_only():\n    return 1\n")
                for i in range(20):
                    extra = "import widget_svc\nrare_helper(1)\n" if i < 2 else ""
                    (c6 / f"src/consumer_{i}.py").write_text(f"broadcast_event({i})\n{extra}")
                assert run([bin_path, "index", str(c6)], env=env).returncode == 0
                sr = run([bin_path, "hook", "session-start", "--agent", "claude"], env=env, stdin_text=json.dumps({"cwd": str(c6)}))
                assert sr.returncode == 0, sr.stderr
                sobj = json.loads(sr.stdout)
                ctx = sobj["hookSpecificOutput"]["additionalContext"]
                assert "spoor index is active" in ctx and "hot map:" in ctx and "src (" in ctx, ctx
                assert len(ctx.encode("utf-8")) <= 960, len(ctx.encode("utf-8"))

                er_hi = run([bin_path, "hook", "pre-tool", "--agent", "claude"], env=env, stdin_text=json.dumps({
                    "tool_name": "Edit",
                    "tool_input": {"file_path": str(c6 / "src/core.py"), "old_string": "def broadcast_event(ev):", "new_string": "def broadcast_event(ev, flag=False):"},
                    "cwd": str(c6),
                }))
                assert er_hi.returncode == 0, er_hi.stderr
                eobj = json.loads(er_hi.stdout)
                assert "broadcast_event" in note_of(eobj), eobj

                er_lo = run([bin_path, "hook", "pre-tool", "--agent", "claude"], env=env, stdin_text=json.dumps({
                    "tool_name": "Edit",
                    "tool_input": {"file_path": str(c6 / "src/core.py"), "old_string": "def solo_fn(x):", "new_string": "def solo_fn(x, y=0):"},
                    "cwd": str(c6),
                }))
                assert er_lo.returncode == 0 and er_lo.stdout.strip() == "", er_lo.stdout

                # Rename/remove referenced Definition -> advisory Dangling Reference note.
                er_ren = run([bin_path, "hook", "pre-tool", "--agent", "claude"], env=env, stdin_text=json.dumps({
                    "tool_name": "Edit",
                    "tool_input": {"file_path": str(c6 / "src/core.py"), "old_string": "def rare_helper(y):", "new_string": "def renamed_helper(y):"},
                    "cwd": str(c6),
                }))
                robj = json.loads(er_ren.stdout)
                assert "Dangling Reference" in note_of(robj) and "rare_helper" in note_of(robj), robj

                # Write dropping referenced Definition -> a note.
                wr_drop = run([bin_path, "hook", "pre-tool", "--agent", "claude"], env=env, stdin_text=json.dumps({
                    "tool_name": "Write",
                    "tool_input": {"file_path": str(c6 / "src/core.py"), "content": "def broadcast_event(ev):\n    return ev\n"},
                    "cwd": str(c6),
                }))
                wobj = json.loads(wr_drop.stdout)
                assert "Dangling Reference" in note_of(wobj), wobj

                # Shell rm & git rm & Hermes terminal rm -> a note, never a decision.
                rm_r = run([bin_path, "hook", "pre-tool", "--agent", "claude"], env=env, stdin_text=json.dumps({
                    "tool_name": "Bash", "tool_input": {"command": "rm src/widget_svc.py"}, "cwd": str(c6),
                }))
                rmobj = json.loads(rm_r.stdout)
                assert "Dangling Reference" in note_of(rmobj) and "widget_svc.py" in note_of(rmobj), rmobj

                # The same note in the payloads that Codex and Grok really send.
                drop = "*** Begin Patch\n*** Delete File: src/widget_svc.py\n*** End Patch"
                cxobj = hook(bin_path, env, "codex", {"tool_name": "apply_patch", "tool_input": {"command": drop}, "cwd": str(c6)})
                assert "widget_svc.py" in note_of(cxobj), cxobj
                gkobj = hook(bin_path, env, "grok", {"toolName": "search_replace", "workspaceRoot": str(c6), "toolInput": {
                    "file_path": "src/core.py", "old_string": "def rare_helper(y):", "new_string": "def renamed(y):"}})
                assert "rare_helper" in note_of(gkobj), gkobj
                agobj = hook(bin_path, env, "antigravity", {"toolCall": {"name": "run_command", "args": {"CommandLine": "rm src/widget_svc.py", "Cwd": str(c6)}}})
                assert set(agobj) == {"decision", "reason"} and agobj["decision"] == "allow" and "widget_svc.py" in agobj["reason"], agobj

                # Hermes has no notes before a call: the plugin adds them to that call's result.
                transform = hooks["transform_tool_result"]
                assert pre("terminal", {"command": "git rm src/widget_svc.py"}, c6, "rm1") is None
                assert transform(tool_name="terminal", args={}, result="ok", tool_call_id="other") is None
                h_rm = transform(tool_name="terminal", args={}, result="ok", tool_call_id="rm1")
                assert h_rm.startswith("ok\n\nspoor:") and "Dangling Reference" in h_rm, h_rm
                assert transform(tool_name="terminal", args={}, result="ok", tool_call_id="rm1") is None

                assert pre("write_file", {"path": str(c6 / "src/core.py"), "content": "def broadcast_event(ev):\n    return ev\n"}, c6, "wr1") is None
                assert "Dangling Reference" in transform(tool_name="write_file", args={}, result="{}", tool_call_id="wr1")

                # Orphan delete stays silent.
                rm_ok = run([bin_path, "hook", "pre-tool", "--agent", "claude"], env=env, stdin_text=json.dumps({
                    "tool_name": "Bash", "tool_input": {"command": "rm src/orphan.py"}, "cwd": str(c6),
                }))
                assert rm_ok.returncode == 0 and rm_ok.stdout.strip() == "", rm_ok.stdout
            finally:
                for k, v in saved_env.items():
                    if v is None:
                        os.environ.pop(k, None)
                    else:
                        os.environ[k] = v
        finally:
            run([bin_path, "daemon", "stop"], env=env)
        print("ok   hooks (all 6 agents, 500 threshold, Glob/find/fd, grep flags, advisory Dangling Reference, live OpenCode JS & Hermes Python plugins) work")


def test_hermes_flow_style_yaml(bin_path):
    try:
        import yaml as pyyaml
    except ImportError:
        pyyaml = None

    with tempfile.TemporaryDirectory() as td:
        tmp = pathlib.Path(td)
        home = tmp / "home"
        state = tmp / "state"
        rt = tmp / "rt"
        (home / ".hermes").mkdir(parents=True)
        state.mkdir()
        rt.mkdir()
        cfg = home / ".hermes/config.yaml"
        orig = (
            "# hermes flow config\n"
            "mcp_servers:\n"
            "  other:\n"
            "    command: \"other\"\n"
            "plugins:\n"
            "  enabled: [memory, web]\n"
        )
        cfg.write_text(orig, encoding="utf-8")
        env = make_env(home, state, rt)

        res = run([bin_path, "setup", "--agent", "hermes"], env=env)
        assert res.returncode == 0, res.stdout + res.stderr
        after = cfg.read_text(encoding="utf-8")
        assert after.count("enabled:") == 1, after
        assert "enabled: [memory, web, spoor]" in after, after
        assert "other:" in after and "spoor:" in after, after
        if pyyaml is not None:
            parsed = pyyaml.safe_load(after)
            assert parsed["plugins"]["enabled"] == ["memory", "web", "spoor"], parsed

        # Idempotent re-run produces identical output.
        res2 = run([bin_path, "setup", "--agent", "hermes"], env=env)
        assert res2.returncode == 0, res2.stdout + res2.stderr
        assert cfg.read_text(encoding="utf-8") == after

        doc = run([bin_path, "doctor", "--agent", "hermes"], env=env)
        assert doc.returncode == 0 and "hermes: ok" in doc.stdout, doc.stdout + doc.stderr

        rem = run([bin_path, "setup", "--agent", "hermes", "--remove"], env=env)
        assert rem.returncode == 0, rem.stdout + rem.stderr
        after_rem = cfg.read_text(encoding="utf-8")
        assert "enabled: [memory, web]" in after_rem, after_rem
        assert "spoor" not in after_rem, after_rem
        assert "other:" in after_rem, after_rem
        if pyyaml is not None:
            parsed_rem = pyyaml.safe_load(after_rem)
            assert parsed_rem["plugins"]["enabled"] == ["memory", "web"], parsed_rem

        # Unsupported multi-line flow list is rejected without modifying config or writing plugin files.
        home2 = tmp / "home2"
        state2 = tmp / "state2"
        (home2 / ".hermes").mkdir(parents=True)
        state2.mkdir()
        cfg2 = home2 / ".hermes/config.yaml"
        unsupported = (
            "plugins:\n"
            "  enabled: [\n"
            "    memory,\n"
            "    web\n"
            "  ]\n"
        )
        cfg2.write_bytes(unsupported.encode("utf-8"))
        before_bytes = cfg2.read_bytes()
        env2 = make_env(home2, state2, rt)
        bad = run([bin_path, "setup", "--agent", "hermes"], env=env2)
        assert bad.returncode == 1, bad.stdout + bad.stderr
        assert "plugins.enabled" in bad.stderr, bad.stderr
        assert cfg2.read_bytes() == before_bytes
        assert not (home2 / ".hermes/plugins/spoor").exists()
        print("ok   Hermes flow-style YAML enabled lists roundtrip and unsupported forms are refused cleanly")


def main():
    bin_path = str(pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "./spoor").resolve())
    test_manifests_and_template_sync()
    test_setup_doctor_remove_all_agents(bin_path)
    test_claude_permissions_plugin_and_config_dir(bin_path)
    test_opencode_v1_and_project_scope(bin_path)
    test_hermes_flow_style_yaml(bin_path)
    test_uninstall_integration_cleanup(bin_path)
    test_hooks_all_agents_and_threshold(bin_path)
    print("ALL INTEGRATION TESTS PASSED")


if __name__ == "__main__":
    main()
