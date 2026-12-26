#!/usr/bin/env python3
"""End-to-end checks of `changes --mode dangling` and `workspace_changes` when nobody names what is gone (issue #25):
renamed and removed Definitions found by themselves, kept across `spoor index`, and names that prove nothing left out.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

SPOOR = os.path.abspath(sys.argv[1])
FILES = {
    "app/pay.py": "def charge_card(user):\n    return user\n\n\ndef keep(x):\n    return x\n\n\nclass Till:\n    def response(self):\n        return 1\n\n    def get(self):\n        return 2\n",
    "app/cart.py": "from app.pay import charge_card, keep\n\ncharge_card(1)\nhooks = [charge_card]\n# charge_card\nname = 'charge_card'\n",
    "app/view.py": "from app.pay import Till\n\nresponse = Till().response()\nprint(response, {}.get('a'))\n",
    "app/other.py": "from bank.api import charge_card\n\ncharge_card(2)\n",
    "app/plain.py": "def total(charge_card):\n    return charge_card + 1\n",
    "web/pay.ts": "export function payNow(a: number) { return a }\n",
    "web/cart.ts": "import { payNow } from './pay'\n\npayNow(1)\n",
    "web/till.js": "function show(till) { return till.response() }\n",
    "web/Pay.vue": "<script>\nimport { payNow } from './pay'\npayNow(2)\n</script>\n",
    "go/run.go": "package run\n\nfunc StartAll() {}\n",
    "go/main.go": "package run\n\nfunc main() { StartAll() }\n",
}


class Repo:
    def __init__(self, base, files):
        self.dir = os.path.join(base, "repo")
        self.env = {**os.environ, "SPOOR_CACHE_DIR": f"{base}/cache", "SPOOR_RUNTIME_DIR": f"{base}/rt"}
        for rel, text in files.items():
            self.write(rel, text)
        subprocess.run(["git", "init", "-q", self.dir], check=True)
        self.run("index", ".")
        assert self.symbols() == []  # attaches the daemon

    def write(self, rel, text):
        path = os.path.join(self.dir, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)

    def swap(self, rel, old, new):
        with open(os.path.join(self.dir, rel)) as f:
            text = f.read()
        assert old in text
        self.write(rel, text.replace(old, new))

    def run(self, *args, cwd=None):
        return subprocess.run([SPOOR, *args], cwd=cwd or self.dir, env=self.env, text=True, capture_output=True)

    def symbols(self):
        d = json.loads(self.run("changes", ".", "--mode", "symbols", "--budget", "0", "--json").stdout)
        return sorted(x["name"] for x in d["deleted"])

    def wait_gone(self, *names):
        # macOS reports an edit a moment after it was made.
        end = time.monotonic() + (2.0 if sys.platform == "darwin" else 0.0)
        while self.symbols() != sorted(names) and time.monotonic() < end:
            time.sleep(0.05)
        assert self.symbols() == sorted(names), self.symbols()

    def dangling(self, *args, cwd=None):
        p = self.run("changes", ".", "--mode", "dangling", "--json", *args, cwd=cwd)
        d = json.loads(p.stdout)
        assert p.returncode == (0 if d["dangling"] else 1), p
        return d

    def mcp(self, **args):
        msgs = [
            {"id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}},
            {"method": "notifications/initialized"},
            {"id": 2, "method": "tools/call", "params": {"name": "workspace_changes", "arguments": {"mode": "dangling", "path": self.dir, "json": True, **args}}},
        ]
        p = subprocess.Popen([SPOOR, "mcp"], env=self.env, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        try:
            for m in msgs:
                p.stdin.write(json.dumps({"jsonrpc": "2.0", **m}) + "\n")
                p.stdin.flush()
                reply = json.loads(p.stdout.readline()) if "id" in m else None
        finally:
            p.stdin.close()
            p.wait(timeout=10)
        return json.loads(reply["result"]["content"][0]["text"])


def lines(d):
    return [(x["file"], x["line"], x["target"]) for x in d["dangling"]]


CART = [("app/cart.py", n, "charge_card") for n in (1, 3, 4)]


def renamed(r):
    d = r.dangling()
    assert lines(d) == [] and d["complete"] and "no deleted files or removed definitions" in d["note"], d
    r.swap("app/pay.py", "def charge_card", "def bill_card")
    r.wait_gone("charge_card")
    d = r.dangling()
    # Not app/other.py, which has it from another module, nor the parameter in app/plain.py.
    assert lines(d) == CART and d["source"] == "daemon" and d["complete"], d
    assert {x["target_kind"] for x in d["dangling"]} == {"removed_definition"} and "removed definitions: charge_card" in d["note"], d
    assert r.mcp()["dangling"] == d["dangling"]
    assert lines(r.dangling(cwd=os.path.join(r.dir, "app"))) == [("cart.py", n, t) for _, n, t in CART]
    print("ok   a renamed Definition is found without being named, in the CLI, over MCP and from a subfolder")

    # Whoever names something gets that and nothing else.
    assert {t for _, _, t in lines(r.dangling("--removed-def", "keep"))} == {"keep"}
    assert lines(r.dangling("--deleted", "nothing/here.py")) == []
    d = r.dangling("--removed-def", "charge_card")
    assert ("app/other.py", 3, "charge_card") in lines(d) and ("app/plain.py", 2, "charge_card") in lines(d), d
    print("ok   explicit --removed-def and --deleted answer only what was asked")

    assert r.run("index", ".").returncode == 0
    r.wait_gone("charge_card")
    d = r.dangling()
    assert lines(d) == CART, d
    assert not d["complete"] and "may be incomplete" in d["note"], d
    assert r.run("index", ".", "--rebuild").returncode == 0
    assert lines(r.dangling()) == CART
    print("ok   it is still found after the Index was built again")

    r.swap("app/pay.py", "def bill_card", "def charge_card")
    r.wait_gone()
    assert lines(r.dangling()) == []
    print("ok   nothing is left once the name is back")


def noise(r):
    r.swap("app/pay.py", "def response", "def answer")
    r.swap("app/pay.py", "def get", "def fetch")
    r.wait_gone("get", "response")
    d = r.dangling()
    # web/till.js cannot call Python. Line 4 has only the variable `response`, and `.get()` of a dict.
    assert lines(d) == [("app/view.py", 3, "response")] and "too common a name: get" in d["note"], d
    print("ok   a removed method is not every variable of that name, and `get` proves nothing")

    r.write("app/copy.py", "def keep(x):\n    return x\n")
    r.swap("app/pay.py", "def keep", "def hold")
    r.wait_gone("get", "keep", "response")
    d = r.dangling()
    assert {t for _, _, t in lines(d)} == {"response"} and "still defined elsewhere: keep" in d["note"], d
    print("ok   a name that is still defined elsewhere is left out, and the answer says so")


def languages(r):
    r.swap("web/pay.ts", "payNow", "payLater")
    r.swap("go/run.go", "StartAll", "BeginAll")
    r.wait_gone("StartAll", "payNow")
    d = r.dangling()
    assert lines(d) == [("go/main.go", 3, "StartAll"), ("web/Pay.vue", 2, "payNow"), ("web/Pay.vue", 3, "payNow"), ("web/cart.ts", 1, "payNow"), ("web/cart.ts", 3, "payNow")], d
    os.remove(os.path.join(r.dir, "app/pay.py"))
    r.wait_gone("StartAll", "Till", "charge_card", "get", "keep", "payNow", "response")
    d = r.dangling("--budget", "0")
    got = [x for x in lines(d) if x[0] == "app/cart.py"]
    # The import is told once, by its file; the uses by their names.
    assert got == [("app/cart.py", 1, "app/pay.py"), ("app/cart.py", 3, "charge_card"), ("app/cart.py", 4, "charge_card")], d
    print("ok   TypeScript, Go and a deleted file with its Definitions")


def many_deleted(r):
    r.write("a/models.py", "x = 1\n")
    r.write("b/models.py", "y = 1\n")
    r.write("b/views.py", "from . import models\n")
    r.write("c.py", "from django.db import models\nimport models\nfrom a import models\nimport django\nopen('django.po')\n")
    r.write("locale/fr/LC_MESSAGES/django.po", "msgid \"a\"\nmsgstr \"b\"\n")
    r.write("locale/de/LC_MESSAGES/django.po", "msgid \"a\"\nmsgstr \"b\"\n")
    r.write("locale/fr/LC_MESSAGES/django.mo", "msgid \"a\"\nmsgstr \"b\"\n")
    assert r.run("index", ".").returncode == 0
    assert r.symbols() == []
    for rel in ("a/models.py", "b/models.py", "locale/fr/LC_MESSAGES/django.po", "locale/de/LC_MESSAGES/django.po", "locale/fr/LC_MESSAGES/django.mo"):
        os.remove(os.path.join(r.dir, rel))
    # Wait for watcher to notice deletions on macOS.
    end = time.monotonic() + (2.0 if sys.platform == "darwin" else 0.0)
    while True:
        ch = json.loads(r.run("changes", ".", "--mode", "files", "--json").stdout)
        dels = {e["rel"] for e in ch["files"] if e["kind"] == "deleted"}
        if len(dels) >= 5 or time.monotonic() >= end:
            break
        time.sleep(0.05)
    assert len(dels) >= 5, dels
    d = r.dangling("--budget", "0")
    got = lines(d)
    assert got == [
        ("b/views.py", 1, "b/models.py"),
        ("c.py", 2, "a/models.py"),
        ("c.py", 3, "a/models.py"),
        ("c.py", 5, "locale/de/LC_MESSAGES/django.po"),
    ], got
    print("ok   duplicate deleted files are reported once and unrelated qualified imports are ignored")


def main():
    for case in (renamed, noise, languages, many_deleted):
        base = tempfile.mkdtemp(prefix="spoor-dangling-")
        r = None
        try:
            r = Repo(base, FILES)
            case(r)
        finally:
            if r:
                r.run("daemon", "stop")
            shutil.rmtree(base, ignore_errors=True)
    print("ALL DANGLING TESTS PASSED")


main()
