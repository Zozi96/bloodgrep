"""Zero-dependency Hermes Agent plugin for spoor.

`pre_tool_call` asks the native `spoor hook` about searches, edits and deletes:
it blocks a search that spoor answers better, and keeps any note about an edit
until `transform_tool_result` can add it to that call's result, because Hermes
has no other way to pass a note to the model. `on_session_start` warms up the
daemon. Always fails open if the binary is absent, times out, or returns
invalid JSON.
"""

import json
import os
import subprocess
from collections import OrderedDict

SPOOR_BIN = os.environ.get("SPOOR_BIN", "spoor")
_PRE_TOOL_TIMEOUT_S = 5
_SESSION_TIMEOUT_S = 10
_TOOLS = frozenset((
    "search_files", "glob", "grep", "terminal", "bash",
    "patch", "edit_file", "edit", "write_file", "write",
))
_MAX_PENDING_NOTES = 64
# Tool call id -> note, from before the call until its result is ready.
_notes = OrderedDict()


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


def _session_cwd():
    """The folder Hermes' tools run in; the hooks do not receive it."""
    cwd = os.path.expanduser(os.environ.get("TERMINAL_CWD") or "")
    return cwd if os.path.isdir(cwd) else os.getcwd()


def _on_pre_tool_call(tool_name="", args=None, tool_call_id="", **_kwargs):
    name = str(tool_name or "").lower()
    if name not in _TOOLS:
        return None
    res = _run_hook(
        "pre-tool",
        {
            "tool_name": name,
            "tool_input": args if isinstance(args, dict) else {},
            "cwd": _session_cwd(),
        },
        _PRE_TOOL_TIMEOUT_S,
    )
    if not isinstance(res, dict):
        return None
    if res.get("action") == "block" and res.get("message"):
        return {"action": "block", "message": str(res["message"])}
    if res.get("additionalContext") and tool_call_id:
        while len(_notes) >= _MAX_PENDING_NOTES:
            _notes.popitem(last=False)
        _notes[tool_call_id] = str(res["additionalContext"])
    return None


def _on_transform_tool_result(result=None, tool_call_id="", **_kwargs):
    note = _notes.pop(tool_call_id, None) if tool_call_id else None
    if note is None or not isinstance(result, str):
        return None
    return f"{result}\n\n{note}"


def _on_session_start(session_id=None, **_kwargs):
    payload = {"cwd": _session_cwd()}
    if session_id:
        payload["session_id"] = str(session_id)
    _run_hook("session-start", payload, _SESSION_TIMEOUT_S)


def register(ctx):
    ctx.register_hook("pre_tool_call", _on_pre_tool_call)
    ctx.register_hook("transform_tool_result", _on_transform_tool_result)
    ctx.register_hook("on_session_start", _on_session_start)
