"""Zero-dependency Hermes Agent plugin for spoor.

Delegates `pre_tool_call` (for `search_files`, `glob`, `terminal`, `bash`,
`grep`, `patch`, `edit_file`, `edit`, `write_file`, and `write`) and
non-mutating `on_session_start` to the native `spoor hook` subcommand.
Always fails open if the binary is absent, times out, or returns invalid JSON.
"""

import json
import os
import subprocess

SPOOR_BIN = os.environ.get("SPOOR_BIN", "spoor")
_PRE_TOOL_TIMEOUT_S = 5
_SESSION_TIMEOUT_S = 10


def _run_hook(event, payload, timeout_s):
    try:
        proc = subprocess.run(
            [SPOOR_BIN, "hook", event, "--agent", "hermes"],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
        if proc.returncode != 0:
            return None
        text = (proc.stdout or "").strip()
        if not text:
            return None
        return json.loads(text)
    except Exception:
        return None


def _on_pre_tool_call(tool_name="", args=None, cwd=None, **_kwargs):
    name = str(tool_name or "").lower()
    if name not in ("search_files", "glob", "terminal", "bash", "grep", "patch", "edit_file", "edit", "write_file", "write"):
        return None
    tool_args = args if isinstance(args, dict) else {}
    effective_cwd = cwd or tool_args.get("workdir") or tool_args.get("cwd") or os.getcwd()
    res = _run_hook(
        "pre-tool",
        {"tool_name": name, "tool_input": tool_args, "cwd": effective_cwd},
        _PRE_TOOL_TIMEOUT_S,
    )
    if isinstance(res, dict):
        if res.get("action") == "block" and res.get("reason"):
            return {"action": "block", "reason": str(res["reason"])}
        if res.get("action") == "allow" and res.get("additionalContext"):
            return {"action": "allow", "additionalContext": str(res["additionalContext"])}
    return None


def _on_session_start(cwd=None, session_id=None, **kwargs):
    effective_cwd = cwd or os.getcwd()
    payload = {"cwd": effective_cwd}
    sid = session_id or kwargs.get("sessionID") or kwargs.get("conversation_id")
    if sid:
        payload["session_id"] = str(sid)
    source = kwargs.get("source")
    if source:
        payload["source"] = str(source)
    _run_hook("session-start", payload, _SESSION_TIMEOUT_S)
    return None


def register(ctx):
    ctx.register_hook("pre_tool_call", _on_pre_tool_call)
    ctx.register_hook("on_session_start", _on_session_start)
