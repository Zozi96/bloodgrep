#!/usr/bin/env python3
"""MCP smoke client for `bloodgrep mcp`: real handshake over stdio,
tools/list, a tools/call search against the small fixture, and the time
limit on slow patterns.
Usage: mcp_client.py <bloodgrep_bin> <fixture_dir>
"""
import json
import os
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

    proc.stdin.write(search_request(3, "BLOODGREP_NEEDLE", fixture))
    proc.stdin.flush()
    r = json.loads(proc.stdout.readline())
    assert r["id"] == 3 and r["result"]["isError"] is False, r
    assert "main.rs" in r["result"]["content"][0]["text"], r
    print("ok   the next search works")

    proc.stdin.close()
    assert proc.wait(timeout=30) == 0


def check_no_orphan(tri, slow_dir):
    proc = subprocess.Popen([tri, "mcp", "--timeout", "600"], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    proc.stdin.write(search_request(1, SLOW_PATTERN, slow_dir))
    proc.stdin.flush()
    assert "scanning" in proc.stderr.readline()  # the search is under way
    proc.kill()
    # The search process shares stderr, so it only ends when both are gone.
    proc.communicate(timeout=5)
    print("ok   killing the server also ends a search in progress")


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
                     "clientInfo": {"name": "bloodgrep-test", "version": "0"}}})
    r = recv()
    assert r["id"] == 1 and r["result"]["serverInfo"]["name"] == "bloodgrep", r
    assert r["result"]["protocolVersion"] == "2024-11-05", r
    print("ok   initialize handshake")

    send({"jsonrpc": "2.0", "method": "notifications/initialized"})
    send({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    r = recv()
    tools = r["result"]["tools"]
    assert len(tools) == 1 and tools[0]["name"] == "search_code", tools
    assert "pattern" in tools[0]["inputSchema"]["required"], tools
    print("ok   tools/list exposes search_code")

    send({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
          "params": {"name": "search_code",
                     "arguments": {"pattern": "BLOODGREP_NEEDLE", "path": fixture}}})
    r = recv()
    assert r["id"] == 3, r
    content = r["result"]["content"][0]["text"]
    assert r["result"]["isError"] is False, r
    assert "main.rs" in content and "secret.rs" not in content, content
    print("ok   tools/call search_code finds needle, respects .gitignore")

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

    proc.stdin.close()
    rc = proc.wait(timeout=30)
    assert rc == 0, rc

    with tempfile.TemporaryDirectory() as slow_dir:
        with open(os.path.join(slow_dir, "line.txt"), "w") as f:
            f.write("a" * 2_000_000 + "\n")
        check_time_limit(tri, fixture, slow_dir)
        check_no_orphan(tri, slow_dir)
    print("ALL MCP TESTS PASSED")


if __name__ == "__main__":
    main()
