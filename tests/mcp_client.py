#!/usr/bin/env python3
"""MCP smoke client for `bloodgrep mcp`: real handshake over stdio,
tools/list, and a tools/call search against the small fixture.
Usage: mcp_client.py <bloodgrep_bin> <fixture_dir>
"""
import json
import subprocess
import sys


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

    proc.stdin.close()
    rc = proc.wait(timeout=30)
    assert rc == 0, rc
    print("ALL MCP TESTS PASSED")


if __name__ == "__main__":
    main()
