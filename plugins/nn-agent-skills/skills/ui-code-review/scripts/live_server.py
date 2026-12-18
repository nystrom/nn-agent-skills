#!/usr/bin/env python3
"""
Serve the ui-code-review page with a live Claude discussion.

    live_server.py serve STATE.json --dir DIR [--port N] [--open]   # background
    live_server.py wait  --dir DIR [--timeout S]                    # background, one at a time
    live_server.py reply --dir DIR --key KEY --file ANSWER.md [--propose LABEL]

The page posts what the reviewer types to /say. `wait` blocks until a message
arrives, prints it, and exits; Claude answers with `reply` and starts `wait`
again. The thread, inbox, and listener files live in DIR, so a restarted server
keeps the discussion.
"""
import argparse
import json
import os
import secrets
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_app import ACCEPT_TEXT, SEVERITY_ORDER, SUGGEST_PREFIX, build_page  # noqa: E402

LOCK = threading.Lock()
MAX_BODY = 64 * 1024   # chat messages are short; a larger body is refused unread
BUSY_SECONDS = 900   # a message taken by `wait` and unanswered this long stops counting as pending


def _thread_add(d, key, who, text, proposal=None):
    rec = {"key": key, "who": who, "text": text, "t": time.time()}
    if proposal:
        rec["proposal"] = proposal
    with open(d / "thread.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")


def _statuses(d):
    f = d / "proposals.json"
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _set_status(d, pid, status):
    st = _statuses(d)
    st[pid] = status
    (d / "proposals.json").write_text(json.dumps(st), encoding="utf-8")


def _find_proposal(d, key, pid):
    """(summary text, action label) of proposal `pid` in thread `key`, or None."""
    f = d / "thread.jsonl"
    for line in (f.read_text(encoding="utf-8").splitlines() if f.exists() else []):
        try:
            m = json.loads(line)
        except ValueError:
            continue
        p = m.get("proposal")
        if m.get("key") == key and p and p.get("id") == pid:
            return m["text"], p["action"]
    return None


def _threads(d):
    out, status = {}, _statuses(d)
    f = d / "thread.jsonl"
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            try:
                m = json.loads(line)
            except ValueError:
                continue
            msg = {"who": m["who"], "text": m["text"]}
            if m.get("proposal"):
                p = m["proposal"]
                msg["proposal"] = {**p, "status": status.get(p["id"], "pending")}
            out.setdefault(m["key"], []).append(msg)
    return out


def _inbox_messages(d):
    """Every well-formed inbox line; a partial line the server is still writing is skipped."""
    f = d / "inbox.jsonl"
    out = []
    for line in (f.read_text(encoding="utf-8").splitlines() if f.exists() else []):
        try:
            m = json.loads(line)
            m["seq"], m["text"]
        except (ValueError, KeyError, TypeError):
            continue
        out.append(m)
    return out


def _inbox(d):
    """(last seq written by the page, last seq consumed by `wait`)."""
    seq = max((m["seq"] for m in _inbox_messages(d)), default=0)
    done_f = d / "inbox.done"
    return seq, int(done_f.read_text()) if done_f.exists() else 0


def _answered(d):
    """Highest inbox seq that a `reply` has answered."""
    f = d / "inbox.answered"
    try:
        return int(f.read_text())
    except (OSError, ValueError):
        return 0


def _busy(d):
    """True while Claude owes the reviewer an answer.

    A message `wait` has taken and no `reply` has answered counts, however many more
    messages arrive meanwhile. A queued message counts only while a listener is there to
    take it. Sequence numbers decide, not file times, because every page message touches
    the thread file.
    """
    seq, done = _inbox(d)
    taken = done > _answered(d) and time.time() - _mtime(d / "inbox.done") < BUSY_SECONDS
    return taken or (seq > done and _waiter_alive(d))


def _enqueue(d, text):
    seq, _ = _inbox(d)
    with open(d / "inbox.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"seq": seq + 1, "text": text, "t": time.time()}) + "\n")


def _finding(state, key):
    """(change, finding) for a thread key `cN:F<i>`, in the order the page lists findings."""
    cid, _, tag = key.partition(":")
    ch = next((c for c in state.get("changes") or [] if c.get("id") == cid), None)
    if ch is None or not tag.startswith("F") or not tag[1:].isdigit():
        return None
    rank = {s: i for i, s in enumerate(SEVERITY_ORDER)}
    finds = sorted(enumerate(ch.get("comments") or []),
                   key=lambda p: (rank.get(str(p[1].get("severity")).lower(), 3), p[0]))
    i = int(tag[1:])
    return (ch, finds[i][1]) if i < len(finds) else None


def _pid_alive(pid):
    if not pid:
        return False
    try:
        os.kill(pid, 0)
        return True
    except (OSError, ValueError):
        return False


def _waiter_alive(d):
    f = d / "wait.pid"
    return f.exists() and _pid_alive(int(f.read_text() or 0))


def _mtime(f):
    return f.stat().st_mtime if f.exists() else 0.0


def cmd_wait(a):
    d = Path(a.dir)
    pidf = d / "wait.pid"
    me = str(os.getpid())
    pidf.write_text(me)   # one listener per review: an older one sees this and steps aside
    deadline = time.time() + a.timeout
    try:
        while time.time() < deadline:
            if not pidf.exists() or pidf.read_text() != me:
                print("replaced by a newer listener")
                return
            seq, done = _inbox(d)
            if seq > done:
                msgs = [m for m in _inbox_messages(d) if m["seq"] > done]
                (d / "inbox.done").write_text(str(max(m["seq"] for m in msgs)))
                print("FROM THE PAGE (typed by the reviewer): " + "\n".join(m["text"] for m in msgs))
                return
            time.sleep(0.3)
        print("timeout: nothing from the page")
        sys.exit(3)
    finally:
        if pidf.exists() and pidf.read_text() == me:
            pidf.unlink()


def cmd_reply(a):
    d = Path(a.dir)
    text = Path(a.file).read_text(encoding="utf-8").strip()
    # everything `wait` has handed over so far is answered by this reply
    (d / "inbox.answered").write_text(str(max(_answered(d), _inbox(d)[1])))
    if a.propose:
        pid = f"p{int(time.time() * 1000)}"
        _thread_add(d, a.key, "claude", text, {"id": pid, "action": a.propose})
        print(f"proposal {pid} attached to {a.key}")
        return
    _thread_add(d, a.key, "claude", text)
    print(f"reply attached to {a.key}")


def cmd_serve(a):
    d = Path(a.dir)
    d.mkdir(parents=True, exist_ok=True)
    state_path = Path(a.state)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _own_origin(self):
            """Refuse what another web page could send: a foreign Host (DNS rebinding) or Origin."""
            port = self.server.server_address[1]
            mine = {f"127.0.0.1:{port}", f"localhost:{port}"}
            origin = self.headers.get("Origin")
            if self.headers.get("Host") not in mine or (origin and origin.split("://", 1)[-1] not in mine):
                self.send_error(403, "not from the review page")
                return False
            return True

        def do_GET(self):
            if not self._own_origin():
                return
            ctype = "application/json"
            route = urlsplit(self.path).path
            if route == "/state":
                data = json.dumps({"version": str(_mtime(d / "thread.jsonl")),
                                   "listening": _waiter_alive(d), "busy": _busy(d)})
            elif route == "/threads":
                data = json.dumps(_threads(d))
            elif route in ("/", "/index.html"):
                # a nonce lets only the page's own script run, so reviewed text that slips
                # into the markup cannot add a handler or a script
                nonce = secrets.token_urlsafe(16)
                try:
                    data = build_page(json.loads(state_path.read_text(encoding="utf-8"))
                                      ).replace("<script>", f'<script nonce="{nonce}">', 1)
                except (OSError, ValueError) as e:
                    self.send_error(500, f"cannot build the page: {e}")
                    return
                csp = (f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'unsafe-inline'; "
                       "connect-src 'self'; img-src data:; base-uri 'none'; form-action 'none'")
                ctype = "text/html; charset=utf-8"
            else:
                self.send_error(404)
                return
            b = data.encode()
            self.send_response(200)
            if ctype.startswith("text/html"):
                self.send_header("Content-Security-Policy", csp)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_POST(self):
            if not self._own_origin():
                return
            # JSON only: a cross-origin page can send text/plain without a preflight, not JSON
            if self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
                self.send_error(415, "send application/json")
                return
            try:
                size = int(self.headers.get("Content-Length", 0))
            except ValueError:
                size = -1
            if size < 0:
                self.send_error(400)
                return
            if size > MAX_BODY:
                self.send_error(413)
                return
            try:
                body = json.loads(self.rfile.read(size))
            except ValueError:
                self.send_error(400)
                return
            if self.path.startswith("/accept"):
                self._accept(str(body.get("key", ""))[:100])
                return
            if self.path.startswith(("/confirm", "/cancel")):
                self._decide(self.path.startswith("/confirm"),
                             str(body.get("key", ""))[:100], str(body.get("id", ""))[:40])
                return
            if not self.path.startswith("/say"):
                self.send_error(404)
                return
            key = str(body.get("key", ""))[:100]
            text = str(body.get("text", ""))[:4000]
            ctx = str(body.get("ctx", ""))[:300]
            if not key or not text.strip():
                self.send_error(400)
                return
            found = _finding(json.loads(state_path.read_text(encoding="utf-8")), key)
            if found and found[1].get("suggested_fix") and \
                    text.strip() == SUGGEST_PREFIX + found[1]["suggested_fix"].strip():
                self._accept(key)   # the suggestion sent unchanged is the same request as the button
                return
            with LOCK:
                _thread_add(d, key, "you", text)
                _enqueue(d, f"[thread {key} | {ctx}] {text}")
            self.send_response(204)
            self.end_headers()

        def _decide(self, confirmed, key, pid):
            """The reviewer answered a proposal. What Claude is told to do is the summary Claude
            wrote, read back from the thread, so the page cannot change the action."""
            with LOCK:
                found = _find_proposal(d, key, pid)
                if not found:
                    self.send_error(404, "no such proposal")
                    return
                if _statuses(d).get(pid, "pending") != "pending":
                    self.send_error(409, "already answered")
                    return
                text, action = found
                _set_status(d, pid, "confirmed" if confirmed else "cancelled")
                _thread_add(d, key, "you", ("Confirmed: " if confirmed else "Cancelled: ") + action)
                if confirmed:
                    _enqueue(d, f"[confirmed | thread {key} | proposal {pid}] The reviewer confirmed: "
                                f"{action}. Do exactly what this summary says, nothing more: {text}")
            self.send_response(204)
            self.end_headers()

        def _accept(self, key):
            """The reviewer pressed Apply suggested fix. The request text comes from the
            state file, never from the browser, so the page cannot choose what to apply."""
            found = _finding(json.loads(state_path.read_text(encoding="utf-8")), key)
            if not found or not found[1].get("suggested_fix"):
                self.send_error(400, "no suggested fix for that finding")
                return
            ch, f = found
            where = f"{ch.get('file', '')}" + (f":{f['line']}" if f.get("line") is not None else "")
            with LOCK:
                _thread_add(d, key, "you", ACCEPT_TEXT)
                _enqueue(d, f"[accept fix | thread {key}] The reviewer pressed Apply suggested fix on "
                            f"finding \"{f.get('title', '')}\" in {where}. Suggested fix: {f['suggested_fix']}")
            self.send_response(204)
            self.end_headers()

    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    (d / "serve.url").write_text(url)
    print(f"serving {url}", flush=True)
    if a.open:
        import webbrowser
        threading.Thread(target=lambda: (time.sleep(0.3), webbrowser.open(url)), daemon=True).start()
    srv.serve_forever()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sv = sub.add_parser("serve")
    sv.add_argument("state")
    sv.add_argument("--dir", required=True)
    sv.add_argument("--port", type=int, default=0)
    sv.add_argument("--open", action="store_true")
    sv.set_defaults(fn=cmd_serve)
    w = sub.add_parser("wait")
    w.add_argument("--dir", required=True)
    w.add_argument("--timeout", type=int, default=3600)
    w.set_defaults(fn=cmd_wait)
    r = sub.add_parser("reply")
    r.add_argument("--dir", required=True)
    r.add_argument("--key", required=True)
    r.add_argument("--file", required=True)
    r.add_argument("--propose", help="short label: the reply asks the reviewer to confirm an action")
    r.set_defaults(fn=cmd_reply)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
