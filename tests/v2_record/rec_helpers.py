"""Helpers for the record (Google Form) tests (never imported by the runtime).

The real socket class and create_connection are kept here before any other helper is imported (the existing helpers disable
sockets on import); they are put back only inside `loopback()`, for the one test that points the real opener at a small HTTP
server on 127.0.0.1 (N-04), and only connections to 127.0.0.1 are allowed there. Everything else runs with the sockets of the
existing helpers disabled and urllib.request.urlopen failing the test (s4e_helpers).

The world: the existing S4-E rig (a bare remote whose path has the mark SECRETMARK_, the real `python -m v2_run` main with a
fake chart and Discord) runs init and seven live mornings with F&G values chosen for a REFERENCE_UNCONFIRMED day, an EXFEAR
CONDITION_MET day and NO_SIGNAL days, with SENT, NOT_SENT, UNKNOWN and a resend that is SENT in the outbox. It is built once
per test class and copied for each test. The history is synthetic (research prices of 2026-07, chosen F&G values): nothing of
the production history is copied. The prefilled link carries the marks SECRETFORM_ (the form id) and entry numbers 917xxxxxxx;
responses carry SECRETBODY_. Expected values come from the rig's own history (read with git directly) and the design's tables
written here again, never from the code under test."""
import contextlib
import io
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import urllib.error
import urllib.request

_REAL = {"socket": socket.socket, "create_connection": socket.create_connection}


def _real_socket_class():
    """The real socket.socket even when another helper replaced it first (a subclass of _socket.socket named socket)."""
    found = _REAL["socket"]
    if isinstance(found, type) and found.__module__ == "socket" and found.__name__ == "socket":
        return found
    import _socket
    for cls in _socket.socket.__subclasses__():
        if cls.__module__ == "socket" and cls.__name__ == "socket":
            return cls
    raise AssertionError("no real socket class")


_REAL_SOCKET = _real_socket_class()
_REAL_CONNECT = _REAL["create_connection"] if _REAL["create_connection"].__module__ == "socket" else None

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
for _p in (ROOT, os.path.join(ROOT, "tests", "v2_run"), os.path.join(ROOT, "tests", "v2_history")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import s4e_helpers as H  # noqa: E402  (existing helper; it disables sockets and the real urlopen)
import v2_record as REC  # noqa: E402
from v2_record import entry as E  # noqa: E402
from v2_record import form as F  # noqa: E402
from v2_record import marks as M  # noqa: E402
from v2_record import rows as RW  # noqa: E402

D, C, R = H.D, H.C, H.R
tgit = C.tgit
MARK = C.MARK
FORM_MARK = "SECRETFORM_"
BODY_MARK = "SECRETBODY_"
FORM_ID = "1FAIpQLSd" + FORM_MARK + "abcdefghij"
ENTRY_BASE = 917000000
ENTRIES = {key: "entry.%d" % (ENTRY_BASE + i * 37) for i, key in enumerate(RW.KEYS)}
FORM_URL = "https://docs.google.com/forms/d/e/%s/formResponse" % FORM_ID
CODE = "1" * 40
UTC = H.UTC
START = H.START                                     # 2026-07-20: the boundary of the rig's history

# The rig's mornings: (D, F&G, Discord behaviour of the morning post)
PLAN = (("2026-07-21", 20, "204"), ("2026-07-22", 35, "400"), ("2026-07-23", 36, "timeout"), ("2026-07-24", 37, "400"),
        ("2026-07-27", 20, "204"), ("2026-07-28", 27, "204"), ("2026-07-29", 40, "204"))
DAYS = tuple(p[0] for p in PLAN)
PLAN_FG = tuple((p[0], p[1]) for p in PLAN)
RESENT_DAY = "2026-07-24"                           # resent (SENT) after its NOT_SENT morning


def prefill(order=None, extra="usp=pp_url&", keys=None):
    """A prefilled link in the form of Google's 'get pre-filled link' (entry.<n>=<key>), keys in `order` (default KEYS)."""
    keys = dict(ENTRIES) if keys is None else keys
    order = list(RW.KEYS) if order is None else order
    query = extra + "&".join("%s=%s" % (keys[k], k) for k in order)
    return "https://docs.google.com/forms/d/e/%s/viewform?%s" % (FORM_ID, query)


PREFILL = prefill()


# --- a fake opener --------------------------------------------------------------------------------------------------------
class Resp(io.BytesIO):
    def __init__(self, data, status, url):
        super().__init__(data)
        self.status, self._url = status, url

    def geturl(self):
        return self._url

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


class FakeForm(object):
    """The open function of a fake opener. Each POST takes the next behaviour (default "200"): "200", "200_elsewhere" (a 200 of
    another URL), "201", "302" (a 3xx status on the response), "e302" / "e404" / "e500" (an HTTPError), "timeout", "url_timeout",
    "refused", "other". `cost` seconds are added to the fake monotonic clock by every POST. Every request is recorded."""

    def __init__(self, clock=None, cost=0):
        self.behaviours, self.requests, self.clock, self.cost = [], [], clock, cost

    def rows(self):
        """The posted rows as {key: value} (decoded with the test's own map of entry names)."""
        names = {v: k for k, v in ENTRIES.items()}
        out = []
        for r in self.requests:
            pairs = urllib.parse.parse_qsl(r["data"].decode("ascii"), keep_blank_values=True, strict_parsing=True)
            out.append({names[n]: v for n, v in pairs})
        return out

    def __call__(self, request, timeout=None):
        url = request.full_url
        self.requests.append({"url": url, "method": request.get_method(), "timeout": timeout, "data": request.data,
                              "headers": {k.lower(): v for k, v in request.header_items()}})
        if self.clock is not None:
            self.clock.t += self.cost
        how = self.behaviours.pop(0) if self.behaviours else "200"
        body = ("<html>" + BODY_MARK + "</html>").encode("ascii")
        if how in ("200", "201", "302"):
            return Resp(body, int(how), url)
        if how == "200_elsewhere":
            return Resp(body, 200, "https://accounts.google.com/" + BODY_MARK)
        if how.startswith("e"):
            raise urllib.error.HTTPError(url, int(how[1:]), "reason " + BODY_MARK, {}, io.BytesIO(body))
        if how == "timeout":
            raise socket.timeout("timed out " + url)
        if how == "url_timeout":
            raise urllib.error.URLError(TimeoutError("timed out " + url))
        if how == "refused":
            raise urllib.error.URLError(ConnectionRefusedError(111, "refused " + url))
        raise RuntimeError("other " + url + " " + BODY_MARK)


import urllib.parse  # noqa: E402  (after the class: used inside it only)


class Mono(object):
    """A fake monotonic clock and its sleep: sleep(n) moves it on by n."""

    def __init__(self):
        self.t, self.sleeps = 1000.0, []

    def __call__(self):
        return self.t

    def sleep(self, n):
        self.sleeps.append(n)
        self.t += n


class Clock(object):
    """The wall clock passed to main: a fixed aware UTC time, plus `step` seconds per call."""

    def __init__(self, now, step=1):
        self.now, self.step, self.calls = now, step, 0

    def __call__(self):
        from datetime import timedelta
        value = self.now + timedelta(seconds=self.step * self.calls)
        self.calls += 1
        return value


NOW = H.aware("2026-07-29", 7, 41)


# --- the world: built once per class, copied per test --------------------------------------------------------------------
class _Holder(object):
    def __init__(self):
        self.cleanups = []

    def addCleanup(self, fn, *args, **kwargs):
        self.cleanups.append((fn, args, kwargs))

    def run(self):
        while self.cleanups:
            fn, args, kwargs = self.cleanups.pop()
            fn(*args, **kwargs)


def build_world():
    """(holder, Work) of the rig after init and the mornings of PLAN and one resend. The caller runs holder.run()."""
    holder = _Holder()
    work, net = H.Work(holder), H.Net(START)
    assert work.init(net, "live").code == 0
    text = D.HEADER
    for day, fg, behaviour in PLAN:
        text += D.decision_line(day, str(fg))
        work.put_ledger(text)
        net.discord = [behaviour]
        work.morning(net, "live", day, sync=False)
    net.discord = ["204"]
    again = work.cmd(net, "resend", "live", "2026-07-29", "09:00",
                     ["--date", RESENT_DAY, "--kind", "morning", "--request-id", "r1"], env={R.SECRET_NAME: H.WEBHOOK})
    assert again.code == 0, again.text
    return holder, work


_WORLD = []


def _drop_world():
    holder = _WORLD[0]
    del _WORLD[:]
    holder.run()


class Copy(object):
    """A copy of a bare remote (the path has the mark) and a fresh work directory with that remote as origin."""

    def __init__(self, case, source):
        base = tempfile.mkdtemp(prefix=MARK + "rec_")
        case.addCleanup(shutil.rmtree, base, True)
        self.path = os.path.join(base, "remote.git")
        shutil.copytree(source, self.path, symlinks=True)
        self.dir = tempfile.mkdtemp(prefix="v2rec_work_")
        case.addCleanup(shutil.rmtree, self.dir, True)
        tgit(self.dir, "init", "-q")
        tgit(self.dir, "remote", "add", "origin", self.path)
        self.summary_dir = tempfile.mkdtemp(prefix="v2rec_summary_")
        case.addCleanup(shutil.rmtree, self.summary_dir, True)
        self.runs = 0

    # reading the remote with git directly
    def heads(self):
        out = C.text(tgit(self.path, "for-each-ref", "--format=%(refname) %(objectname)", "refs/heads/"))
        return {line.split(" ")[0][len("refs/heads/"):]: line.split(" ")[1] for line in out.splitlines()}

    def names(self, ref):
        out = tgit(self.path, "ls-tree", "-z", "--name-only", "refs/heads/" + ref, check=False)
        return sorted(n.decode("utf-8") for n in out.stdout.split(b"\0") if n) if out.returncode == 0 else []

    def blob(self, ref, name):
        proc = tgit(self.path, "cat-file", "blob", "refs/heads/%s:%s" % (ref, name), check=False)
        return proc.stdout if proc.returncode == 0 else None

    def subjects(self, ref):
        proc = tgit(self.path, "log", "--format=%s%x00%an%x00%ae", "refs/heads/" + ref, check=False)
        return C.text(proc).splitlines() if proc.returncode == 0 else []

    def history(self, ref="v2-state"):
        return json.loads(self.blob(ref, "history.json").decode("utf-8"))

    def marks(self):
        return {n[:-5]: json.loads(self.blob(M.REF, n).decode("ascii")) for n in self.names(M.REF)}

    def plant(self, ref, files, parent="HEAD~", message="planted"):
        entries = []
        for name, data in sorted(files.items()):
            blob = C.text(tgit(self.path, "hash-object", "-w", "--stdin", data=data))
            entries.append("100644 blob %s\t%s\n" % (blob, name))
        tree = C.text(tgit(self.path, "mktree", data="".join(entries).encode("utf-8")))
        if parent == "HEAD~":
            parent = self.heads().get(ref)
        args = ["commit-tree", tree, "-m", message] + ([] if parent is None else ["-p", parent])
        commit = C.text(tgit(self.path, *args))
        tgit(self.path, "update-ref", "refs/heads/" + ref, commit)
        return commit

    def copy_ref(self, source, target):
        tgit(self.path, "update-ref", "refs/heads/" + target, self.heads()[source])

    def hook(self, name, script):
        path = os.path.join(self.path, "hooks", name)
        with open(path, "wb") as f:
            f.write(("#!/bin/sh\n" + script + "\n").encode("utf-8"))
        os.chmod(path, 0o755)

    def run(self, form=None, mode="live", env=None, mono=None, now=NOW, extra=(), workdir=None, prefill_text=PREFILL):
        """main(...) with the fake opener and clocks. Returns a Result (code, text, summary, kv)."""
        self.runs += 1
        summary = os.path.join(self.summary_dir, "summary_%d.md" % self.runs)
        environment = {"GITHUB_STEP_SUMMARY": summary}
        if prefill_text is not None:
            environment[E.SECRET_NAME] = prefill_text
        environment.update(env or {})
        mono = mono or Mono()
        form = form if form is not None else FakeForm(mono)
        lines = []
        argv = ["--mode", mode, "--workdir", workdir or self.dir, "--code-version", CODE,
                "--start-after", START] + list(extra)
        code = E.main(argv, env=environment, out=lines.append, now_fn=Clock(now), monotonic=mono, sleep=mono.sleep,
                      open_fn=form)
        content = None
        if os.path.exists(summary):
            with open(summary, "rb") as f:
                content = f.read().decode("utf-8")
        result = H.Result(code, "\n".join(lines), content, None)
        result.form, result.mono = form, mono
        return result


class WorldCase(object):
    """Mixin for unittest.TestCase: the world is built once per class; copy() gives a fresh copy of its remote."""

    @classmethod
    def setUpClass(cls):
        if not _WORLD:                          # one world per test module (removed when the module ends)
            _WORLD.extend(build_world())
            import unittest
            unittest.addModuleCleanup(_drop_world)
        cls._holder, cls._work = _WORLD

    def copy(self):
        return Copy(self, self._work.remote.path)

    def applies(self, copy):
        """{D: APPLY event} of the rig's history, read with json (every APPLY of the rig is effective)."""
        return {e["d"]: e for e in copy.history()["events"] if e["kind"] == "APPLY"}


# --- the loopback server (N-04) -----------------------------------------------------------------------------------------
@contextlib.contextmanager
def loopback(answers):
    """A small HTTP server on 127.0.0.1 with the real sockets put back for its time only. answers: {path: (status, headers)}.
    Yields (base URL, list of the requests it received as (method, path, body))."""
    import http.server

    seen = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def _answer(self):
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else b""
            seen.append((self.command, self.path, body))
            status, headers = answers.get(self.path, (404, {}))
            data = ("<html>" + BODY_MARK + "</html>").encode("ascii")
            self.send_response(status)
            for k, v in headers.items():
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = _answer

        def log_message(self, *args):
            pass

    blocked = {"socket": socket.socket, "create_connection": socket.create_connection}

    def connect_local(address, *args, **kwargs):
        if address[0] != "127.0.0.1":
            raise AssertionError("only 127.0.0.1 is allowed in the loopback test")
        return _REAL_CONNECT(address, *args, **kwargs)

    socket.socket = _REAL_SOCKET
    socket.create_connection = connect_local
    server = None
    try:
        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05})
        thread.daemon = True
        thread.start()
        try:
            yield "http://127.0.0.1:%d" % server.server_address[1], seen
        finally:
            server.shutdown()
            thread.join(10)
    finally:
        if server is not None:
            server.server_close()
        socket.socket = blocked["socket"]
        socket.create_connection = blocked["create_connection"]


def leaks(text):
    """The marks and the secret parts (form id, entry numbers, URLs) that must never appear in a record."""
    found = [m for m in (MARK, FORM_MARK, BODY_MARK, "SECRETTOKEN_", "SECRETPATH", FORM_ID, "91700", "entry.", "docs.google",
                         "viewform", "formResponse") if m in text]
    import re
    return found + (["http"] if re.search(r"http(?!_[0-9]{3}\b)", text) else [])
