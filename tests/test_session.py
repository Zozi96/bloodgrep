#!/usr/bin/env python3
"""Session memory (ADR-0005 §11): what a session was sent is not sent again,
and is never called unchanged without proof.
Usage: test_session.py [./spoor]
"""
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time

SPOOR = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "./spoor")
WORK = tempfile.mkdtemp()
os.environ["SPOOR_RUNTIME_DIR"] = os.path.join(WORK, "rt")
for name in ("SPOOR_SESSION", "SPOOR_SEEN"):
    os.environ.pop(name, None)


def settle():
    """Longer than a tick of the clock of file times: a file that changed
    within one before a search is sent again, and rightly so."""
    time.sleep(0.05)


def write(repo, name, text, keep_time=False):
    path = os.path.join(repo, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    before = os.stat(path) if keep_time else None
    with open(path, "w") as f:
        f.write(text)
    if before:
        os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))


def make_repo(name, files=6):
    repo = os.path.join(WORK, name)
    for i in range(files):
        write(repo, f"f{i}.rs", f"fn a{i}() {{ tok_one(); }}\nlet b{i} = tok_one({i});\n\ntok_two {i}\n")
    subprocess.run([SPOOR, "index", repo], check=True, stdout=subprocess.DEVNULL)
    settle()
    return repo


class Server:
    def __init__(self, repo, *args, **env):
        self.repo, self.rid = repo, 0
        self.proc = subprocess.Popen([SPOOR, "mcp", *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     text=True, env={**os.environ, **env})

    def send(self, obj):
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", **obj}) + "\n")
        self.proc.stdin.flush()

    def call(self, pattern="tok_one", **args):
        self.rid += 1
        self.send({"id": self.rid, "method": "tools/call",
                   "params": {"name": "search_code", "arguments": {"pattern": pattern, "path": self.repo, **args}}})
        r = json.loads(self.proc.stdout.readline())
        assert r["id"] == self.rid, r
        return r["result"]

    def text(self, pattern="tok_one", **args):
        r = self.call(pattern, **args)
        assert not r["isError"], r
        return "\n".join(c["text"] for c in r["content"])

    def doc(self, pattern="tok_one", **args):
        if "schema" not in args:
            args["schema"] = "v1"
        r = self.call(pattern, json=True, **args)
        assert not r["isError"], r
        d = json.loads(r["content"][0]["text"])
        for q in d.get("queries", [d]):
            if "total_matches" in q:
                assert q["shown_matches"] + q["omitted_matches"] + q.get("earlier_matches", 0) == q["total_matches"], q
        return d

    def close(self):
        self.proc.stdin.close()
        assert self.proc.wait(timeout=10) == 0


def sent(d):
    return sorted(f"{os.path.basename(f['path'])}:{m['line']}" for f in d["files"] for m in f["matches"])


def known(d):
    return {os.path.basename(f["path"]): f["in_context"] for f in d["files"] if "in_context" in f}


def changed(d):
    return sorted(os.path.basename(f["path"]) for f in d["files"] if f.get("changed_since_sent"))


ALL = sorted(f"f{i}.rs:{n}" for i in range(6) for n in (1, 2))
KNOWN = {f"f{i}.rs": ["1-2"] for i in range(6)}


def test_references():
    repo = make_repo("refs")
    s = Server(repo)
    first = s.doc()
    assert sent(first) == ALL and "session" not in first and known(first) == {}, first
    again = s.doc()
    assert sent(again) == [] and known(again) == KNOWN and again["shown_matches"] == 12, again
    assert again["session"] == {"seen": "refs", "verified": True, "in_context_matches": 12, "in_context_files": 6}, again
    assert again["usage"]["tokens"] < first["usage"]["tokens"], (first["usage"], again["usage"])
    # Another search that overlaps sends only what is new.
    over = s.doc("tok_one|tok_two")
    assert sent(over) == [f"f{i}.rs:4" for i in range(6)] and known(over) == KNOWN, over
    # So does one from a folder further down, by another path to it.
    write(repo, "sub/g.rs", "tok_one\n")
    settle()
    s.doc()
    sub = s.doc(path=os.path.join(repo, "sub") + "/")
    assert known(sub) == {"g.rs": ["1"]} and sent(sub) == [], sub
    # Text says the same, one line for a file, and never without a note.
    text = s.text()
    assert re.search(r"^\[in context: \S+/f0\.rs:1-2, unchanged\]$", text, re.M) and "L1: fn a0()" not in text, text
    assert "did not repeat 13 matches in 7 files" in text and "seen=full" in text, text
    # Lines that are clipped somewhere else are other lines to the reader.
    write(repo, "long.rs", "x" * 300 + " left_tok " + "y" * 300 + " right_tok " + "z" * 300 + "\n")
    settle()
    assert sent(s.doc("left_tok")) == ["long.rs:1"] == sent(s.doc("right_tok")) and known(s.doc("right_tok")) == {"long.rs": ["1"]}
    s.close()
    print("ok   what a session was sent comes back as references")


def test_freed_budget():
    repo = make_repo("room", files=40)
    s = Server(repo)
    seen = set()
    for _ in range(8):
        d = s.doc(budget=900, overview="off")
        assert d["usage"]["tokens"] <= 900 and not seen & set(sent(d)), d
        seen |= set(sent(d))
    alone = Server(repo).doc(budget=900, overview="off")
    assert len(seen) > 2 * len(sent(alone)), (len(seen), len(sent(alone)))
    # The caps are for what is new too.
    t = Server(repo)
    assert len(t.doc(max_files=3, overview="off")["files"]) == 3
    d = t.doc(max_files=3, overview="off")
    assert len(sent(d)) == 6 and len(known(d)) == 3, d
    # Cursors and memory do not get in each other's way.
    c = Server(repo)
    first = c.doc(max_files=5, overview="off")
    second = c.doc(max_files=5, overview="off", cursor=first["next"])
    assert "session" not in second and "cursor_drift" not in second and len(sent(second)) == 10, second
    third = c.doc(max_files=5, overview="off", cursor=first["next"], seen="delta")
    assert third["session"]["in_context_matches"] == 10 == len(sent(third)) and not set(sent(third)) & set(sent(first) + sent(second)), third
    assert len(known(c.doc(max_files=5, overview="off"))) == 15
    print("ok   references make room for new results")


def test_delta_and_changes():
    repo = make_repo("delta")
    s = Server(repo)
    s.doc()
    none = s.doc(seen="delta")
    assert none["files"] == [] and none["session"]["in_context_matches"] == 12 and none["truncated"] is False, none
    assert "left out 12 matches in 6 files" in s.text(seen="delta")
    write(repo, "f1.rs", "tok_one is new\nfn a1() { tok_one(); }\nlet b1 = tok_one(1);\n")
    write(repo, "new.rs", "tok_one\n")
    os.remove(os.path.join(repo, "f5.rs"))
    settle()
    d = s.doc(seen="delta")
    assert sent(d) == ["f1.rs:1", "f1.rs:2", "f1.rs:3", "new.rs:1"] and changed(d) == ["f1.rs"], d
    assert d["session"] == {"seen": "delta", "verified": True, "in_context_matches": 8, "in_context_files": 4, "changed_files": 1, "deleted_files": 1}, d
    assert d["deleted_since_sent"] == ["f5.rs"], d
    assert d["total_matches"] == 12 and sent(s.doc(seen="delta")) == [], d
    # A change is told once, with the lines as they are now, in every mode.
    for how, args in (("f2.rs", {}), ("f3.rs", {"seen": "full"}), ("f4.rs", {"seen": "delta"})):
        write(repo, how, "tok_one changed\n")
        settle()
        # Also when another search is the first to touch the file.
        d = s.doc("tok_one changed", **args)
        assert changed(d) == [how] and f"{how}:1" in sent(d), (how, d)
        assert changed(s.doc("tok_one changed", **args)) == [], how
    write(repo, "f2.rs", "tok_one once more\n")
    settle()
    text = s.text()
    assert "f2.rs (1 matches, changed since it was sent)" in text and "1 files changed since" in text, text
    s.close()
    print("ok   a delta has what is new or changed, and changes are flagged")


def test_no_proof():
    repo = make_repo("proof")
    s = Server(repo)

    def sent_again(why, files=6):
        settle()
        d = s.doc()
        got = {m.split(":")[0] for m in sent(d)}
        assert len(got) == files and changed(d) == [], (why, d)
        # Once the daemon has caught up with the changes, there is proof again.
        end = time.time() + 20
        while True:
            settle()
            if known(s.doc()) == KNOWN:
                return d
            assert time.time() < end, why

    s.doc()
    assert known(s.doc()) == KNOWN
    # A new daemon knows nothing.
    subprocess.run([SPOOR, "daemon", "stop"], check=True, stdout=subprocess.DEVNULL)
    sent_again("daemon restart")
    # Another index: nobody watched in between.
    subprocess.run([SPOOR, "index", repo, "--rebuild"], check=True, stdout=subprocess.DEVNULL)
    assert sent_again("rebuild")["session"]["unverified_files"] == 6
    # Same size, and the modification time set back.
    line = "fn aX() { tok_one(); }\nlet b0 = tok_one(0);\n\ntok_two 0\n"
    write(repo, "f0.rs", line, keep_time=True)
    d = sent_again("time set back", files=1)
    assert sent(d) == ["f0.rs:1", "f0.rs:2"] and "aX" in next(f for f in d["files"] if f["matches"])["matches"][0]["text"], d
    # Another file with the same size and time moved into its place.
    st = os.stat(os.path.join(repo, "f0.rs"))
    other = os.path.join(WORK, "other.rs")
    with open(other, "w") as f:
        f.write(line.replace("aX", "aY"))
    os.utime(other, ns=(st.st_atime_ns, st.st_mtime_ns))
    os.replace(other, os.path.join(repo, "f0.rs"))
    d = sent_again("moved into place", files=1)
    assert sent(d) == ["f0.rs:1", "f0.rs:2"] and "aY" in next(f for f in d["files"] if f["matches"])["matches"][0]["text"], d
    # More events than the system keeps while the daemon does not look.
    pid = int(open(os.path.join(os.environ["SPOOR_RUNTIME_DIR"], "daemon.info")).read().split("\t")[1])
    queue = "/proc/sys/fs/inotify/max_queued_events"
    if os.path.exists(queue) and int(open(queue).read()) <= 20000:
        os.kill(pid, signal.SIGSTOP)
        try:
            a, b = (os.path.join(repo, n) for n in ("x1.txt", "x2.txt"))
            for _ in range(int(open(queue).read()) // 4):
                for p in (a, b):
                    with open(p, "w") as f:
                        f.write("x")
        finally:
            os.kill(pid, signal.SIGCONT)
        assert sent_again("queue overflow")["session"]["unverified_files"] == 6
    # More changes than the journal holds.
    for i in range(10001):
        with open(os.path.join(repo, f"many{i}.txt"), "w") as f:
            f.write("x")
    assert sent_again("journal overflow")["session"]["unverified_files"] == 6
    # Without the daemon there is no memory, and who asks is told.
    for args in ({"no_daemon": True}, {"scan": True}):
        d = s.doc(seen="delta", **args)
        assert sent(d) == ALL and d["session"] == {"seen": "delta", "verified": False, "in_context_matches": 0}, (args, d)
        assert "session" not in s.doc(**args)
        assert "nothing proves what this session was sent" in s.text(seen="refs", **args)
    s.close()
    print("ok   whatever cannot be proven unchanged is sent again")


def test_opt_out_and_identity():
    repo = make_repo("who")
    s, other = Server(repo), Server(repo)
    s.doc()
    assert sent(other.doc()) == ALL, "another connection is another session"
    full = s.doc(seen="full")
    assert sent(full) == ALL and full["session"]["in_context_matches"] == 0, full
    assert "L1: fn a0()" in s.text(seen="full")
    assert known(s.doc()) == KNOWN
    # A subagent behind the same server, by name.
    assert sent(s.doc(session="sub")) == ALL and known(s.doc(session="sub")) == KNOWN
    assert s.call(seen="some")["isError"] and s.call(session="x" * 201)["isError"]
    # Paths alone are not code: neither kept back nor remembered.
    assert "f0.rs" in s.text(files_with_matches=True) and "session" not in s.doc(files_only=True)
    n = Server(repo)
    n.text(files_with_matches=True), n.doc(files_only=True)
    assert sent(n.doc()) == ALL
    # The host can name the session, and turn this off.
    a, b = Server(repo, SPOOR_SESSION="host-1"), Server(repo, SPOOR_SESSION="host-1")
    a.doc(), a.doc("nothing_at_all")
    assert known(b.doc()) == KNOWN
    off = Server(repo, SPOOR_SEEN="full")
    off.doc()
    assert sent(off.doc()) == ALL
    # What did not arrive does not count: cancelled, or killed at the limit.
    c = Server(repo, "--timeout", "1")
    c.doc()
    c.send({"method": "notifications/cancelled", "params": {"requestId": c.rid}})
    assert sent(c.doc()) == ALL
    assert c.call(r"(?:\w??){4000}[~%]", path=os.path.dirname(slow()))["isError"]
    assert known(c.doc()) == KNOWN
    # After a compaction, Tier 1 forgets only the matching SPOOR_SESSION;
    # Tier 2 falls back to the compacted repo without touching other repos.
    s.doc()
    for source, forgets in (("startup", False), ("compact", True), ("clear", True)):
        subprocess.run([SPOOR, "hook", "session-start", "--agent", "claude"], check=True, stdout=subprocess.DEVNULL,
                       input=json.dumps({"cwd": repo, "source": source, "session_id": "abc"}), text=True)
        assert (sent(s.doc()) == ALL) is forgets, source
        s.doc()
    s1, s2 = Server(repo, SPOOR_SESSION="hook-t1-a"), Server(repo, SPOOR_SESSION="hook-t1-b")
    s1.doc(), s1.doc("nothing_at_all")
    s2.doc(), s2.doc("nothing_at_all")
    subprocess.run([SPOOR, "hook", "session-start", "--agent", "claude"], check=True, stdout=subprocess.DEVNULL,
                   input=json.dumps({"cwd": repo, "source": "compact", "session_id": "hook-t1-a"}), text=True)
    assert sent(s1.doc()) == ALL, "Tier 1 must forget matching session"
    assert known(s2.doc()) == KNOWN, "Tier 1 must preserve sibling session in same repo"
    s1.close(), s2.close()
    repo_b = make_repo("who_b")
    sa, sb = Server(repo), Server(repo_b)
    sa.doc(), sa.doc("nothing_at_all")
    sb.doc(), sb.doc("nothing_at_all")
    subprocess.run([SPOOR, "hook", "session-start", "--agent", "claude"], check=True, stdout=subprocess.DEVNULL,
                   input=json.dumps({"cwd": repo, "source": "compact", "session_id": "unmatched-id"}), text=True)
    assert sent(sa.doc()) == ALL, "Tier 2 must forget compacted repo when session id does not match"
    assert known(sb.doc()) == KNOWN, "Tier 2 must preserve sessions in other repos"
    sa.close(), sb.close()
    print("ok   sessions are told apart, can opt out, and end with their context")


def slow():
    path = os.path.join(WORK, "slow", "line.txt")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write("a" * 2000000 + "\n")
    return path


def test_batch():
    repo = make_repo("batch")
    s = Server(repo)
    s.doc()
    d = s.doc("tok_two", also=[{"pattern": "tok_one"}, {"pattern": "tok_"}])
    two, one, both = d["queries"]
    assert sent(two) == [f"f{i}.rs:4" for i in range(6)] and known(one) == KNOWN == known(both) and sent(both) == [], d
    assert all(f["shown_elsewhere"] == [{"line": 4, "query": 1}] for f in both["files"]) and "session" not in two, both
    d = s.doc("tok_two", also=[{"pattern": "tok_one"}], seen="delta")
    assert all(q["files"] == [] for q in d["queries"]) and "did not repeat 18 matches" in s.text("tok_two", also=[{"pattern": "tok_one"}])
    # Room for what is new is shared out as well.
    small = s.text("tok_two", also=[{"pattern": "tok_one"}], budget=300)
    assert len(small.split("\nnote:")[0]) <= 1200, small
    s.close()
    print("ok   batches use the same memory")


def test_cli():
    repo = make_repo("cli")

    def run(*args, rc=0, **env):
        p = subprocess.run([SPOOR, "search", "tok_one", repo, *args], capture_output=True, text=True, env={**os.environ, **env})
        assert p.returncode == rc, p
        return p

    def doc(*args, **env):
        return json.loads(run("--json", *args, **env).stdout)

    plain = run().stdout
    # Nobody said who is asking, so nothing is kept back, however often.
    assert sent(doc()) == sent(doc()) == ALL and "session" not in doc()
    assert sent(doc(SPOOR_SESSION="c0")) == sent(doc(SPOOR_SESSION="c0")) == ALL
    first = doc("--session", "c1")
    assert sent(first) == ALL and first["session"]["verified"] is True, first
    p = run("--json", "--session", "c1")
    assert known(json.loads(p.stdout)) == KNOWN and "did not repeat 12 matches" in p.stderr, p
    assert doc("--seen", "delta", SPOOR_SESSION="c1")["files"] == []
    assert sent(doc("--session", "c1", "--seen", "full")) == ALL
    assert known(doc("--session", "c1", "--also", "tok_two")["queries"][0]) == KNOWN
    # The memory is the daemon's, so an MCP server under that name shares it.
    assert known(Server(repo).doc(session="c1")) == KNOWN
    # Text for people is what it always was, and takes no session.
    assert run().stdout == plain == run(SPOOR_SESSION="c1", SPOOR_SEEN="delta").stdout
    ranked = run("--order", "ranked", SPOOR_SESSION="c1").stdout
    assert ranked == run("--order", "ranked").stdout and "in context" not in ranked
    for bad in (["--session", "c1"], ["--seen", "refs"], ["--json", "--seen", "refs"], ["--json", "--seen", "x"], ["--json", "--session", ""], ["--session"]):
        p = run(*bad, rc=2)
        assert p.stdout == "" and p.stderr, p
    d = doc("--session", "c1", "--no-daemon")
    assert sent(d) == ALL and d["session"]["verified"] is False, d
    print("ok   the CLI keeps nothing back unless it is told whose session it is")


def test_never_wrong(seconds):
    """Edit files in every way while searching. Whatever is called unchanged
    has to have been on disk, as it was sent, at some time in the request."""
    repo = make_repo("race", files=4)
    names = [f"r{i}.rs" for i in range(3)]
    history = {n: [] for n in names}  # (from when it can be there, text)
    stop = threading.Event()

    def put(n, k):
        text = f"tok_race {k:08d}\n"
        path = os.path.join(repo, n)
        history[n].append((time.monotonic(), f"tok_race {k:08d}"))
        if k % 3 == 0 and os.path.exists(path):
            write(repo, n, text, keep_time=True)
        elif k % 3 == 1:
            write(repo, ".tmp", text)
            os.rename(os.path.join(repo, ".tmp"), path)
        else:
            write(repo, n, text)
        history[n].append((time.monotonic(), None))  # by now, only this

    def edit():
        k = 100
        while not stop.is_set():
            for n in names:
                k += 1
                put(n, k)
            time.sleep((0, 0.001, 0.03, 0.12)[k // 3 % 4])

    for i, n in enumerate(names):
        put(n, i)
    settle()
    thread = threading.Thread(target=edit)
    thread.start()
    s, has = Server(repo), {}
    refs = calls = 0
    try:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            start = time.monotonic()
            d = s.doc("tok_race", fresh=calls % 7 == 3)
            done = time.monotonic()
            calls += 1
            for f in d["files"]:
                n = os.path.basename(f["path"])
                if "in_context" in f:
                    refs += 1
                    past = list(history[n])
                    there, last = set(), None
                    for t, text in past:
                        if t > done:
                            break
                        if text is None:  # written: what was before is gone
                            if t < start:
                                there = {last}
                        else:
                            there.add(text)
                            last = text
                    assert has[n] in there, (n, has[n], there, d)
                for m in f["matches"]:
                    has[n] = m["text"]
            if calls % 3 == 0:
                time.sleep(0.01)
    finally:
        stop.set()
        thread.join()
    s.close()
    assert refs > 20, (refs, calls)
    print(f"ok   {refs} references in {calls} searches during constant edits, none of them wrong")


def main():
    try:
        test_references()
        test_freed_budget()
        test_delta_and_changes()
        test_no_proof()
        test_opt_out_and_identity()
        test_batch()
        test_cli()
        test_never_wrong(float(os.environ.get("SPOOR_RACE_S", "3")))
        print("ALL SESSION TESTS PASSED")
    finally:
        subprocess.run([SPOOR, "daemon", "stop"], stdout=subprocess.DEVNULL)
        shutil.rmtree(WORK, ignore_errors=True)


if __name__ == "__main__":
    main()
