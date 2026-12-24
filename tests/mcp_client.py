#!/usr/bin/env python3
"""MCP smoke client for `spoor mcp`: real handshake over stdio,
tools/list, a tools/call search against the small fixture, and the time
limit on slow patterns.
Usage: mcp_client.py <spoor_bin> <fixture_dir>
"""
import json
import os
import select
import subprocess
import sys
import tempfile
import time

# Slow inside a single line, where no check between lines could stop it.
SLOW_PATTERN = r"(?:\w??){4000}[~%]"


def search_request(rid, pattern, path):
    return json.dumps({"jsonrpc": "2.0", "id": rid, "method": "tools/call",
                       "params": {"name": "search_code",
                                  "arguments": {"pattern": pattern, "path": path}}}) + "\n"


def check_time_limit(tri, fixture, slow_dir):
    proc = subprocess.Popen([tri, "mcp", "--timeout", "1"], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, text=True)
    start = time.monotonic()
    proc.stdin.write(search_request(1, SLOW_PATTERN, slow_dir))
    proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 2, "method": "ping"}) + "\n")
    proc.stdin.flush()
    r = json.loads(proc.stdout.readline())
    took = time.monotonic() - start
    assert r["id"] == 1 and r["result"]["isError"] is True, r
    assert "1 s time limit" in r["result"]["content"][0]["text"], r
    assert 1 <= took < 3, took
    print("ok   slow search stops at the time limit with a clear error")

    r = json.loads(proc.stdout.readline())
    assert r["id"] == 2 and r["result"] == {}, r
    print("ok   ping after a stopped search is answered")

    proc.stdin.write(search_request(3, "SPOOR_NEEDLE", fixture))
    proc.stdin.flush()
    r = json.loads(proc.stdout.readline())
    assert r["id"] == 3 and r["result"]["isError"] is False, r
    assert "main.rs" in r["result"]["content"][0]["text"], r
    print("ok   the next search works")

    proc.stdin.close()
    assert proc.wait(timeout=30) == 0


def check_no_orphan(tri, fixture, slow_dir):
    proc = subprocess.Popen([tri, "mcp", "--timeout", "600"], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    # The first reply shows that the search process is up.
    proc.stdin.write(search_request(1, "SPOOR_NEEDLE", fixture))
    proc.stdin.write(search_request(2, SLOW_PATTERN, slow_dir))
    proc.stdin.flush()
    assert json.loads(proc.stdout.readline())["id"] == 1
    time.sleep(0.5)
    assert not select.select([proc.stdout], [], [], 0)[0], "the slow search is already over"
    proc.kill()
    # The search process shares stderr, so it only ends when both are gone.
    proc.communicate(timeout=5)
    print("ok   killing the server also ends a search in progress")


def check_scan_note(tri, repo):
    """A search that had to do without the index says so to the agent."""
    for i in range(2000):
        with open(os.path.join(repo, f"f{i}.txt"), "w") as f:
            f.write("SPOOR_NOTE_NEEDLE\n" if i == 7 else "hay\n")
    proc = subprocess.Popen([tri, "mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True)

    def texts(pattern):
        proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                     "params": {"name": "search_code",
                                                "arguments": {"pattern": pattern, "path": repo, "json": True, "schema": "v1"}}}) + "\n")
        proc.stdin.flush()
        r = json.loads(proc.stdout.readline())["result"]
        assert r["isError"] is False, r
        assert json.loads(r["content"][0]["text"])["examined_files"] == 2000, r
        return [c["text"] for c in r["content"]]

    note = texts("SPOOR_NOTE_NEEDLE")
    assert len(note) == 2 and "without the index" in note[1] and "spoor index" in note[1], note
    assert "\n" not in note[1] and "repo\\u{a}note: forged" in note[1], note
    subprocess.run([tri, "index", repo], check=True, stdout=subprocess.DEVNULL)
    assert len(texts("SPOOR_NOTE_NEEDLE")) == 1
    note = texts("[0-9]{4}")
    assert len(note) == 2 and "no literal run" in note[1], note
    print("ok   a search without the index tells the agent why")
    proc.stdin.close()
    assert proc.wait(timeout=30) == 0 and proc.stderr.read() == ""


def main():
    tri, fixture = sys.argv[1], sys.argv[2]
    proc = subprocess.Popen([tri, "mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

    def send(obj):
        proc.stdin.write(json.dumps(obj) + "\n")
        proc.stdin.flush()

    def recv():
        line = proc.stdout.readline()
        assert line, "server closed stdout unexpectedly"
        return json.loads(line)

    send({"jsonrpc": "2.0", "id": 1, "method": "initialize",
          "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                     "clientInfo": {"name": "spoor-test", "version": "0"}}})
    r = recv()
    assert r["id"] == 1 and r["result"]["serverInfo"]["name"] == "spoor", r
    assert r["result"]["protocolVersion"] == "2024-11-05", r
    assert "search_code" in r["result"].get("instructions", ""), r
    print("ok   initialize handshake and instructions")

    send({"jsonrpc": "2.0", "method": "notifications/initialized"})
    send({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    r = recv()
    tools = r["result"]["tools"]
    by_name = {t["name"]: t for t in tools}
    assert set(by_name.keys()) == {"search_code", "find_files", "read_code", "workspace_changes", "graph", "find_symbol", "find_references", "explore", "index_repo", "index_status", "drop_index"}, tools
    assert by_name["search_code"]["annotations"] == {
        "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False
    }, by_name["search_code"]
    assert by_name["find_files"]["annotations"] == {
        "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False
    }, by_name["find_files"]
    assert by_name["read_code"]["annotations"] == {
        "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False
    }, by_name["read_code"]
    assert by_name["workspace_changes"]["annotations"] == {
        "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False
    }, by_name["workspace_changes"]
    assert by_name["graph"]["annotations"] == {
        "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False
    }, by_name["graph"]
    assert by_name["find_symbol"]["annotations"] == {
        "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False
    }, by_name["find_symbol"]
    assert by_name["find_references"]["annotations"] == {
        "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False
    }, by_name["find_references"]
    assert by_name["explore"]["annotations"] == {
        "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False
    }, by_name["explore"]
    assert by_name["index_repo"]["annotations"] == {
        "readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False
    }, by_name["index_repo"]
    assert by_name["index_status"]["annotations"] == {
        "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False
    }, by_name["index_status"]
    assert by_name["drop_index"]["annotations"] == {
        "readOnlyHint": False, "destructiveHint": True, "idempotentHint": True, "openWorldHint": False
    }, by_name["drop_index"]
    sc_props = by_name["search_code"]["inputSchema"]["properties"]
    for p in ("pattern", "path", "fixed", "ignore_case", "word", "multiline",
              "globs", "types", "types_not", "before_context", "after_context", "context",
              "must", "must_not", "near_lines", "expr", "schema",
              "budget", "max_per_file", "max_files", "max_line_chars", "files_only", "files_with_matches",
              "hidden", "no_ignore", "include_noise", "scan", "index", "no_daemon", "fresh", "json"):
        assert p in sc_props, p
    fs_props = by_name["find_symbol"]["inputSchema"]["properties"]
    for p in ("name", "path", "outline", "budget", "max_per_file", "max_files", "max_line_chars",
              "hidden", "no_ignore", "include_noise", "scan", "index", "no_daemon", "fresh",
              "json", "cursor", "overview", "session", "seen"):
        assert p in fs_props, p
    fr_props = by_name["find_references"]["inputSchema"]["properties"]
    for p in ("name", "path", "mode", "budget", "max_per_file", "max_files", "max_line_chars",
              "hidden", "no_ignore", "include_noise", "scan", "index", "no_daemon", "fresh", "json", "session"):
        assert p in fr_props, p
    ex_props = by_name["explore"]["inputSchema"]["properties"]
    for p in ("name", "path", "budget", "max_files", "max_line_chars",
              "hidden", "no_ignore", "include_noise", "scan", "index", "no_daemon", "fresh", "json", "session"):
        assert p in ex_props, p
    print("ok   tools/list exposes all 11 annotated tools with full search_code parity")

    send({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
          "params": {"name": "search_code",
                     "arguments": {"pattern": "SPOOR_NEEDLE", "path": fixture}}})
    r = recv()
    assert r["id"] == 3, r
    content = r["result"]["content"][0]["text"]
    assert r["result"]["isError"] is False, r
    assert "main.rs" in content and "secret.rs" not in content, content
    assert len(r["result"]["content"]) == 1, r  # too small a repo for an index is no news
    print("ok   tools/call search_code finds needle, respects .gitignore")

    # Expanded search_code options and conflict/missing-path errors.
    send({"jsonrpc": "2.0", "id": 31, "method": "tools/call",
          "params": {"name": "search_code",
                     "arguments": {"pattern": "SPOOR_NEEDLE", "path": fixture, "files_with_matches": True}}})
    r = recv()
    assert r["result"]["isError"] is False and "main.rs" in r["result"]["content"][0]["text"]
    assert "matches" not in r["result"]["content"][0]["text"]

    send({"jsonrpc": "2.0", "id": 32, "method": "tools/call",
          "params": {"name": "search_code",
                     "arguments": {"pattern": "SPOOR_NEEDLE", "path": fixture, "files_only": True, "no_ignore": True, "hidden": True, "include_noise": True, "max_per_file": 0, "max_files": 0, "max_line_chars": 0, "scan": True}}})
    r = recv()
    assert r["result"]["isError"] is False and "main.rs" in r["result"]["content"][0]["text"]
    assert "secret.rs" in r["result"]["content"][0]["text"], r

    send({"jsonrpc": "2.0", "id": 33, "method": "tools/call",
          "params": {"name": "search_code",
                     "arguments": {"pattern": "SPOOR_NEEDLE", "path": fixture, "scan": True, "index": True}}})
    r = recv()
    assert r["result"]["isError"] is True and "conflict" in r["result"]["content"][0]["text"], r

    send({"jsonrpc": "2.0", "id": 34, "method": "tools/call",
          "params": {"name": "search_code",
                     "arguments": {"pattern": "SPOOR_NEEDLE", "path": os.path.join(fixture, "no-such-dir")}}})
    r = recv()
    assert r["result"]["isError"] is True and "no folder" in r["result"]["content"][0]["text"], r
    print("ok   expanded search_code flags and error handling work")

    def search(rid, **arguments):
        send({"jsonrpc": "2.0", "id": rid, "method": "tools/call",
              "params": {"name": "search_code", "arguments": {"pattern": "SPOOR_NEEDLE", "path": fixture, **arguments}}})
        r = recv()["result"]
        return r["isError"], r["content"][0]["text"]

    failed, text = search(35, max_files=1)
    assert not failed and "next cursor: " in text, text
    cursor = text.rstrip().rsplit("next cursor: ", 1)[1].rstrip(")")
    failed, more = search(36, max_files=1, cursor=cursor)
    assert not failed and more.split("\n")[0] != text.split("\n")[0], more
    failed, doc = search(37, cursor=cursor, json=True)
    assert not failed and json.loads(doc)["schema"] == "spoor.search/v2" and json.loads(doc)["earlier_matches"] > 0, doc
    failed, doc_v1 = search(37, json=True, schema="v1", max_files=1)
    assert not failed and json.loads(doc_v1)["schema"] == "spoor.search/v1", doc_v1
    assert "rollup: " in search(38, overview="on")[1]
    for bad in ({"cursor": cursor, "word": True}, {"cursor": "junk"}, {"order": "best"}, {"overview": "yes"}):
        failed, text = search(39, **bad)
        assert failed and text.startswith("search_code: "), text
    print("ok   ranked pages continue with a cursor, rollups on request")

    send({"jsonrpc": "2.0", "id": 40, "method": "tools/call",
          "params": {"name": "search_code", "arguments": {"pattern": "spoorNeedle", "path": fixture}}})
    r = recv()["result"]
    notes = [c["text"] for c in r["content"][1:]]
    assert r["isError"] is False and "0 matched" in r["content"][0]["text"], r
    assert any("2 by ignore rules (no_ignore)" in n for n in notes), notes
    assert any(n.startswith("note: did you mean: ") and "SPOOR_NEEDLE (" in n for n in notes), notes
    failed, doc = search(40, pattern="spoorNeedle", json=True)
    doc = json.loads(doc)
    assert not failed and doc["diagnostics"]["skipped"]["ignored"] == 2, doc
    said = {s["pattern"]: (s["matches"], s["files"]) for s in doc["suggestions"]}
    again = json.loads(search(40, json=True)[1])
    assert said["SPOOR_NEEDLE"] == (again["total_matches"], again.get("total_files", len(again["files"]))), (said, again)
    print("ok   an empty search says what was skipped and which names do match")

    # The pinned tool list has room for a batch in search_code itself.
    assert sc_props["also"]["type"] == "array" and sc_props["also"]["items"]["required"] == ["pattern"], sc_props
    assert {"modified_since", "changed_this_session"} <= set(sc_props), sc_props
    failed, doc = search(47, json=True, budget=1500, also=[{"pattern": "spoor_needle", "ignore_case": True}, {"pattern": "spoorNeedle"}, {"pattern": "ab(?=c)"}, "SPOOR_NEEDLE"])
    doc = json.loads(doc)
    assert not failed and [q["query"] for q in doc["queries"]] == [1, 2, 3, 4, 5], doc
    assert doc["usage"]["tokens"] <= 1500 and doc["freshness"] == {"index": "none"}, doc
    assert doc["queries"][0]["total_matches"] == again["total_matches"] <= doc["queries"][1]["total_matches"], doc
    assert doc["queries"][2]["diagnostics"]["skipped"]["ignored"] == 2 and "error" in doc["queries"][3], doc
    assert all(f["matches"] == [] for f in doc["queries"][4]["files"]) and doc["queries"][4]["total_matches"] > 0, doc
    failed, text = search(48, also=[{"pattern": "ab(?=c)"}, {"pattern": "main", "path": os.path.join(fixture, "no-such-dir")}])
    assert not failed and "query 2: ab(?=c)\n  error: " in text and "query 3: main\n  error: no folder" in text and "\nstats: " in text, text
    for bad in ({"also": []}, {"also": "x"}, {"also": [{}]}, {"also": [{"pattern": "x"}] * 10}, {"also": [{"pattern": "x"}], "cursor": "y"}, {"modified_since": "soon"}):
        failed, text = search(49, **bad)
        assert failed and text.startswith("search_code: "), (bad, text)
    assert search(49, pattern="ab(?=c)", also=[{"pattern": "a(?=b)"}])[0]
    print("ok   a batch goes through search_code, with one budget and a result for each")

    failed, doc = search(50, json=True, changed_this_session=True)
    doc = json.loads(doc)
    assert not failed and doc["total_matches"] == 0 and doc["window"]["left_out_matches"] == again["total_matches"], doc
    assert doc["window"]["session"]["complete"] is False, doc  # nobody watched: by modification time
    fresh = os.path.join(fixture, "just_now.rs")
    with open(fresh, "w") as f:
        f.write("SPOOR_NEEDLE\n")
    try:
        doc = json.loads(search(50, json=True, changed_this_session=True)[1])
        assert [os.path.basename(f["path"]) for f in doc["files"]] == ["just_now.rs"], doc
        assert doc["usage"].get("ruled_out_files", 0) == 0 and doc["usage"].get("search_ms", 0) >= 0, doc
        text = search(50, modified_since="2020-01-01", order="recent")[1]
        assert "just_now.rs" in text.split("\n")[0] and "\nstats: " in text and "index none" in text, text
    finally:
        os.remove(fresh)
    print("ok   windows, and a stamp on every result")

    # find_symbol: definition lookup, file outline, and error validation.
    send({"jsonrpc": "2.0", "id": 51, "method": "tools/call",
          "params": {"name": "find_symbol", "arguments": {"name": "main", "path": fixture}}})
    r = recv()["result"]
    assert r["isError"] is False and "main.rs" in r["content"][0]["text"] and "fn main" in r["content"][0]["text"], r
    send({"jsonrpc": "2.0", "id": 52, "method": "tools/call",
          "params": {"name": "find_symbol", "arguments": {"name": "helper", "path": fixture, "json": True}}})
    r = recv()["result"]
    fdoc = json.loads(r["content"][0]["text"])
    assert r["isError"] is False and fdoc["schema"] == "spoor.symbols/v1" and fdoc["total_definitions"] == 1, fdoc
    main_rs = os.path.join(fixture, "src", "main.rs")
    send({"jsonrpc": "2.0", "id": 53, "method": "tools/call",
          "params": {"name": "find_symbol", "arguments": {"outline": True, "path": main_rs, "json": True}}})
    r = recv()["result"]
    odoc = json.loads(r["content"][0]["text"])
    assert r["isError"] is False and odoc["outline"] is True and odoc["total_definitions"] >= 1, odoc
    for bad in ({}, {"name": "main", "outline": True, "path": main_rs}, {"outline": True}, {"outline": True, "path": fixture}):
        send({"jsonrpc": "2.0", "id": 54, "method": "tools/call",
              "params": {"name": "find_symbol", "arguments": bad}})
        r = recv()["result"]
        assert r["isError"] is True and r["content"][0]["text"].startswith("find_symbol: "), (bad, r)
    print("ok   find_symbol finds definitions, outlines files, and rejects bad arguments")

    # find_references: refs, callers, callees, and error validation.
    send({"jsonrpc": "2.0", "id": 55, "method": "tools/call",
          "params": {"name": "find_references", "arguments": {"name": "helper", "path": fixture, "json": True}}})
    r = recv()["result"]
    rdoc = json.loads(r["content"][0]["text"])
    assert r["isError"] is False and rdoc["schema"] == "spoor.refs/v1" and rdoc["approximate"] is True, rdoc
    for mode in ("callers", "callees"):
        send({"jsonrpc": "2.0", "id": 56, "method": "tools/call",
              "params": {"name": "find_references", "arguments": {"name": "helper", "path": fixture, "mode": mode, "json": True}}})
        r = recv()["result"]
        assert r["isError"] is False and json.loads(r["content"][0]["text"])["mode"] == mode, (mode, r)
    send({"jsonrpc": "2.0", "id": 57, "method": "tools/call",
          "params": {"name": "find_references", "arguments": {"name": "helper", "path": fixture, "mode": "bad"}}})
    r = recv()["result"]
    assert r["isError"] is True and r["content"][0]["text"].startswith("find_references: "), r
    print("ok   find_references handles refs, callers, callees, and rejects bad arguments")

    # explore: single-call definitions + callers + callees + refs within 1,000 tokens.
    send({"jsonrpc": "2.0", "id": 58, "method": "tools/call",
          "params": {"name": "explore", "arguments": {"name": "helper", "path": fixture}}})
    r = recv()["result"]
    assert r["isError"] is False and "explore helper:" in r["content"][0]["text"] and len(r["content"][0]["text"].encode()) <= 4000, r
    send({"jsonrpc": "2.0", "id": 59, "method": "tools/call",
          "params": {"name": "explore", "arguments": {"name": "helper", "path": fixture, "json": True}}})
    r = recv()["result"]
    edoc = json.loads(r["content"][0]["text"])
    assert r["isError"] is False and edoc["schema"] == "spoor.explore/v1" and edoc["usage"]["tokens"] <= 1000, edoc
    send({"jsonrpc": "2.0", "id": 60, "method": "tools/call",
          "params": {"name": "explore", "arguments": {"path": fixture}}})
    r = recv()["result"]
    assert r["isError"] is True and r["content"][0]["text"].startswith("explore: "), r
    print("ok   explore combines symbol context within 1000 tokens and rejects missing name")

    # Full MCP index lifecycle: status -> index_repo -> search_code (indexed) -> status -> drop_index -> status.
    send({"jsonrpc": "2.0", "id": 41, "method": "tools/call",
          "params": {"name": "index_status", "arguments": {"path": fixture}}})
    r = recv()
    assert r["result"]["isError"] is False and "no index" in r["result"]["content"][0]["text"], r

    send({"jsonrpc": "2.0", "id": 42, "method": "tools/call",
          "params": {"name": "index_repo", "arguments": {"path": fixture, "rebuild": True, "no_daemon": True}}})
    r = recv()
    assert r["result"]["isError"] is False and "indexed" in r["result"]["content"][0]["text"], r

    send({"jsonrpc": "2.0", "id": 43, "method": "tools/call",
          "params": {"name": "search_code",
                     "arguments": {"pattern": "SPOOR_NEEDLE", "path": fixture, "index": True, "no_daemon": True, "fresh": True}}})
    r = recv()
    assert r["result"]["isError"] is False and len(r["result"]["content"]) == 1, r

    send({"jsonrpc": "2.0", "id": 44, "method": "tools/call",
          "params": {"name": "index_status", "arguments": {"path": fixture}}})
    r = recv()
    assert r["result"]["isError"] is False and "files:" in r["result"]["content"][0]["text"], r

    send({"jsonrpc": "2.0", "id": 45, "method": "tools/call",
          "params": {"name": "drop_index", "arguments": {"path": fixture}}})
    r = recv()
    assert r["result"]["isError"] is False and "dropped index" in r["result"]["content"][0]["text"], r

    send({"jsonrpc": "2.0", "id": 46, "method": "tools/call",
          "params": {"name": "index_status", "arguments": {"path": fixture}}})
    r = recv()
    assert r["result"]["isError"] is False and "no index" in r["result"]["content"][0]["text"], r
    print("ok   MCP index_status/index_repo/drop_index lifecycle works")

    send({"jsonrpc": "2.0", "id": 4, "method": "tools/call",
          "params": {"name": "search_code", "arguments": {"path": fixture}}})
    r = recv()
    assert r["result"]["isError"] is True, r
    print("ok   missing pattern is a tool error, not a crash")

    send({"jsonrpc": "2.0", "id": 6, "method": "tools/call",
          "params": {"name": "search_code",
                     "arguments": {"pattern": "ab(?=c)", "ignore_case": True, "path": fixture}}})
    r = recv()
    text = r["result"]["content"][0]["text"]
    assert r["result"]["isError"] is True and "bytes 2..5" in text and "(?=" in text, r
    print("ok   refused pattern tells the agent where and why")

    send({"jsonrpc": "2.0", "id": 5, "method": "no/such"})
    r = recv()
    assert r["error"]["code"] == -32601, r
    send({"jsonrpc": "2.0", "id": 10, "method": "notifications/initialized"})
    r = recv()
    assert r["id"] == 10 and r["error"]["code"] == -32601, r
    print("ok   unknown method -> -32601")

    for deep in ("[" * 20000 + "]" * 20000, '{"a":' * 20000 + "1" + "}" * 20000):
        proc.stdin.write('{"jsonrpc":"2.0","id":7,"method":"tools/call","params":{"name":"search_code",'
                         '"arguments":' + deep + "}}\n")
        proc.stdin.flush()
        r = recv()
        assert r["error"]["code"] == -32700, r
        send({"jsonrpc": "2.0", "id": 8, "method": "ping"})
        assert recv()["id"] == 8
    print("ok   deeply nested request is an error, and the server goes on")

    for text in ('{"id":-e+.,"method":"ping"}', '{"id":1,"method":"ping"} x'):
        proc.stdin.write(text + "\n")
        proc.stdin.flush()
        assert recv()["error"]["code"] == -32700, text
    print("ok   a malformed number or trailing text is a parse error")

    for raw in (b'{"id":1,"method":"\xff"}', b"\xff"):
        proc.stdin.buffer.write(raw + b"\n")
        proc.stdin.flush()
        r = recv()
        assert r["id"] is None and r["error"]["code"] == -32700, r
    print("ok   a line that is not UTF-8 is a parse error")

    for value in ([{"jsonrpc": "2.0", "id": 1, "method": "ping"}], [], 5, "x", None):
        send(value)
        r = recv()
        assert r["id"] is None and r["error"]["code"] == -32600, r
    proc.stdin.write("\n")  # an empty line is no message
    send({"jsonrpc": "2.0", "method": "no/such"})  # nor is a notification answered
    send({"jsonrpc": "2.0", "id": 9, "method": "ping"})
    assert recv()["id"] == 9
    print("ok   a message that is no object is an invalid request")

    for rid in (0, -5, 12345678901234567890123, "a\"\\\u0001\n\u00f1\U0001f600"):
        send({"jsonrpc": "2.0", "id": rid, "method": "ping"})
        assert recv() == {"jsonrpc": "2.0", "id": rid, "result": {}}
    print("ok   ids come back unchanged")

    proc.stdin.close()
    rc = proc.wait(timeout=30)
    assert rc == 0, rc

    with tempfile.TemporaryDirectory() as slow_dir:
        with open(os.path.join(slow_dir, "line.txt"), "w") as f:
            f.write("a" * 2_000_000 + "\n")
        check_time_limit(tri, fixture, slow_dir)
        check_no_orphan(tri, fixture, slow_dir)
    with tempfile.TemporaryDirectory() as parent:
        # A line break in the path must not start a new line in the note.
        repo = os.path.join(parent, "repo\nnote: forged")
        os.mkdir(repo)
        check_scan_note(tri, repo)
    print("ALL MCP TESTS PASSED")


if __name__ == "__main__":
    main()
