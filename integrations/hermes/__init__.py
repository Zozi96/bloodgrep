"""Zero-dependency Hermes Agent plugin for bloodgrep.

Delegates `pre_tool_call` (for `search_files` and `terminal`) and
`on_session_start` to the native `bloodgrep hook` subcommand.
Always fails open if the binary is absent, times out, or returns invalid JSON.
"""

import json
import os
import subprocess

BLOODGREP_BIN = os.environ.get("BLOODGREP_BIN", "bloodgrep")
_PRE_TOOL_TIMEOUT_S = 5
_SESSION_TIMEOUT_S = 10


def _run_hook(event, payload, timeout_s):
    try:
        proc = subprocess.run(
            [BLOODGREP_BIN, "hook", event, "--agent", "hermes"],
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
    if name not in ("search_files", "terminal", "bash", "grep"):
        return None
    tool_args = args if isinstance(args, dict) else {}
    effective_cwd = cwd or tool_args.get("workdir") or tool_args.get("cwd") or os.getcwd()
    res = _run_hook(
        "pre-tool",
        {"tool_name": name, "tool_input": tool_args, "cwd": effective_cwd},
        _PRE_TOOL_TIMEOUT_S,
    )
    if isinstance(res, dict) and res.get("action") == "block" and res.get("reason"):
        return {"action": "block", "reason": str(res["reason"])}
    return None


def _on_session_start(cwd=None, **_kwargs):
    effective_cwd = cwd or os.getcwd()
    _run_hook("session-start", {"cwd": effective_cwd}, _SESSION_TIMEOUT_S)
    return None


def register(ctx):
    ctx.register_hook("pre_tool_call", _on_pre_tool_call)
    ctx.register_hook("on_session_start", _on_session_start)
