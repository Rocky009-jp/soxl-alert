"""python -m v2_record --mode dry|live --workdir <checkout of the private repository> [--code-version <sha>] [--start-after D]

The record of the judgments on a Google Form (design 2..6): a separate step after the morning run, that never touches the
judgment, the state, the outbox or the Discord post. It reads three refs of the mode through Git.fetch (the remote, never a
local commit that a failed push of the morning run left): the history (only the effective APPLY records of a validated history make
rows, N-03), the pinned market.json (the SOXL close of D) and the outbox (the notice column, N-05); in a live run also the marks
of v2-record. Then, oldest first, at most MAX_ROWS rows that have no mark: POST one row, add its mark by one commit and one
push, wait PAUSE seconds, the next (N-02). No new POST starts after BUDGET seconds from the start; the run stops at the first
failure (the rest waits for the next morning). A dry run reads the dry refs, makes the rows and sends and writes nothing (no
secret is read, no v2-dry-record exists).

The record of a run (standard output and the Actions summary) holds fixed words, dates, counts and seconds only: never the
secret, a URL, the form id, an entry number, a response body, a path, the output of git or the text of an exception."""
import argparse
import datetime as dt
import os
import re
import shutil
import sys
import tempfile
import time

from v2_git_store import Git, GitError
from v2_git_store.git import REGULAR_MODES, valid_name
from v2_history_publish import read_history_bytes
from v2_inputs import MarketPin
from v2_notify import MORNING, LocalOutbox, NotifyError

from . import form as F
from .marks import REF as MARK_REF, Marks
from .rows import RecordError, effective_applies, is_date, notice_word, row_values

MODES = {
    "dry": {"state": "v2-dry-state", "outbox": "v2-dry-outbox", "market": "v2-dry-market", "record": None},
    "live": {"state": "v2-state", "outbox": "v2-outbox", "market": "v2-market", "record": MARK_REF},
}
SECRET_NAME = "V2_RECORD_FORM_PREFILL"
SUMMARY_NAME = "GITHUB_STEP_SUMMARY"
START_AFTER = "2026-11-05"          # the GENESIS boundary of the live history (D-4: the first row is D=2026-11-06)
BUDGET = 90                         # seconds from the start: no new POST after it (N-02)
MAX_ROWS = 40
PAUSE = 1                           # seconds between two rows
GIT_TIMEOUT = 20                    # seconds of one git command (N-02)
HISTORY_NAME = "history.json"
_SHA = re.compile(r"[0-9a-f]{40}")


def utc_now():
    """The one clock of the program (UTC, with its time zone)."""
    return dt.datetime.now(dt.timezone.utc)


class Stop(Exception):
    """The run stops here: `by` is the part (history, marks, market, outbox, row, config, post, push) and `word` a fixed word."""

    def __init__(self, by, word):
        super().__init__(by)
        self.by, self.word = by, word


class Record(object):
    def __init__(self):
        self.lines = []

    def add(self, key, value):
        self.lines.append("- %s: %s" % (key, value))


def why(error):
    """The only thing that is ever shown of an unexpected exception: its type name and, when it is a text, its `code`."""
    code = getattr(error, "code", None)
    return type(error).__name__ + ("（%s）" % code if type(code) is str else "")


# --- reading the refs ---------------------------------------------------------------------------------------------------
def read_history(git, ref):
    """(events, HistoryCheck) of history.json at the head of the remote ref. A failure of git, a missing ref or file, or a
    history that validate_history refuses stops the run before anything is sent (N-03)."""
    data, failed = None, False
    try:
        head = git.fetch(ref)
        data = None if head is None else git.blob(head, HISTORY_NAME)
    except GitError:
        failed = True
    if failed:
        raise Stop("history", "record_history_unreadable")
    if data is None:
        raise Stop("history", "record_history_missing")
    history, check = None, None
    try:
        history, check = read_history_bytes(data)
    except Exception:                           # any refusal of the checker: nothing is sent
        history = None
    if history is None:
        raise Stop("history", "record_history_invalid")
    return history.to_dict()["events"], check


def read_soxl(git, ref, clock):
    """{date: close} of SOXL in the pinned market.json at the head of the remote ref."""
    rows, failed, invalid = None, False, False
    try:
        head, _through, rows, _digest = MarketPin(git, ref, clock).read()
        if head is None:
            invalid = True
    except GitError:
        failed = True
    except Exception:                           # InputError(input_market_pin_invalid) and the like
        invalid = True
    if failed:
        raise Stop("market", "record_market_unreadable")
    if invalid:
        raise Stop("market", "record_market_invalid")
    return {d: v[0] for d, v in rows["SOXL"].items()}


def outbox_snapshot(git, ref, scratch):
    """A LocalOutbox over a copy of the outbox ref's tree, made once (RP-01: a failure of git stops the run; "unknown" in the
    notice column comes only from what the outbox holds, UNKNOWN or DAMAGED). Read only: nothing is ever written to it."""
    files, failed = {}, False
    try:
        head = git.fetch(ref)
        if head is not None:
            for name, (mode, kind, sha) in git.tree(head).items():
                if kind != "blob" or mode not in REGULAR_MODES or not valid_name(name):
                    raise GitError("git_failed", "tree")
                files[name] = git.blob_of(sha)
    except GitError:
        failed = True
    if failed:
        raise Stop("outbox", "record_outbox_unreadable")
    if head is None:
        raise Stop("outbox", "record_outbox_missing")
    mirror = tempfile.mkdtemp(prefix="v2record_outbox_", dir=scratch)
    for name, data in files.items():
        with open(os.path.join(mirror, name), "xb") as f:
            f.write(data)
    return LocalOutbox(mirror, "file_sync_only")


def notice_of(outbox, d):
    """The notice column of D (N-05): the D-morning original and every resend of it, as the outbox reads them."""
    failed = False
    try:
        statuses = [outbox.status(d, MORNING).status]
        statuses += [outbox.status(d, MORNING, rid).status for rid in outbox.resend_ids(d, MORNING)]
    except NotifyError:
        failed = True
    if failed:
        raise Stop("outbox", "record_outbox_unreadable")
    return notice_word(statuses)


# --- one run ------------------------------------------------------------------------------------------------------------
class Run(object):
    """Everything of one run, passed in: the mode, the Git, the clock (aware UTC), the monotonic clock, sleep, the open function
    of the opener, the secret's text (None in a dry run), the code version, the start boundary and a scratch directory."""

    def __init__(self, mode, git, now_fn, monotonic, sleep, open_fn, prefill, code_version, start_after, scratch):
        self.mode, self.git, self.now_fn, self.monotonic, self.sleep = mode, git, now_fn, monotonic, sleep
        self.open_fn, self.prefill, self.code_version = open_fn, prefill, code_version
        self.start_after, self.scratch = start_after, scratch
        self.refs = MODES[mode]
        self.pending = self.changed = self.sent = self.rows_made = 0
        self.sent_through = None
        self.stopped_by, self.failed = None, None

    def go(self):
        t0 = self.monotonic()
        try:
            self._go(t0)
        except Stop as stop:
            self.stopped_by, self.failed = stop.by, stop.word
        return t0

    def _go(self, t0):
        events, check = read_history(self.git, self.refs["state"])
        applies = effective_applies(events, check, self.start_after)
        marks = None
        marked = {}
        if self.refs["record"] is not None:
            marks = Marks(self.git, self.refs["record"])
            try:
                marked = marks.read()
            except RecordError as error:
                raise Stop("marks", error.code)
        self.changed = sum(1 for d, h in marked.items()
                           if d > self.start_after and (d not in applies or applies[d]["event_hash"] != h))
        pending = sorted(d for d in applies if d not in marked)
        self.pending = len(pending)
        if not pending:                         # nothing to send: no other ref is read, no connection to the form
            return
        batch = pending[:MAX_ROWS]
        soxl = read_soxl(self.git, self.refs["market"], self.now_fn)
        outbox = outbox_snapshot(self.git, self.refs["outbox"], self.scratch)
        if marks is None:                       # dry: the rows are made and checked, nothing is sent or written
            for d in batch:
                self._row(applies[d], soxl, outbox)
            return
        config = None
        try:
            config = F.parse_prefill(self.prefill)
        except RecordError as error:
            raise Stop("config", error.code)
        for i, d in enumerate(batch):
            if i:
                self.sleep(PAUSE)
            if self.monotonic() - t0 >= BUDGET:
                raise Stop("budget", None)
            event = applies[d]
            values = self._row(event, soxl, outbox)
            word = F.post(self.open_fn, config.url, config.body(values))
            if word is not None:
                raise Stop("post", word)
            word = marks.add(d, event["event_hash"], self.now_fn().strftime("%Y-%m-%dT%H:%M:%SZ"), self.code_version,
                             self.now_fn())
            if word is not None:
                raise Stop("push", word)
            self.sent += 1
            self.sent_through = d
        if len(pending) > len(batch):
            raise Stop("limit", None)

    def _row(self, event, soxl, outbox):
        d = event["d"]
        values = None
        try:
            values = row_values(event, soxl.get(d), notice_of(outbox, d))
        except RecordError as error:
            raise Stop("row", error.code)
        self.rows_made += 1
        return values


# --- arguments and the record ---------------------------------------------------------------------------------------------
class _ArgsError(Exception):
    """A wrong argument. It carries no text: the value of an argument is never shown."""


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise _ArgsError()


def _parse(argv):
    parser = _Parser(prog="v2_record", add_help=False, allow_abbrev=False)
    for name in ("--mode", "--workdir", "--code-version", "--start-after"):
        parser.add_argument(name, default=None)
    parsed, bad = None, None
    try:
        parsed = parser.parse_args(list(argv))
    except (_ArgsError, SystemExit):
        bad = "arguments"
    if bad is not None:
        return None, bad
    if parsed.mode not in MODES:
        return None, "mode"
    if not parsed.workdir:
        return None, "workdir"
    if parsed.start_after is None:
        parsed.start_after = START_AFTER
    if not is_date(parsed.start_after):
        return None, "start_after"
    return parsed, None


def _finish(rec, code, env, out):
    rec.add("exit_code", code)
    text = "\n".join(["### v2_record"] + rec.lines)
    out(text)
    path = env.get(SUMMARY_NAME)
    if path:
        failed = False
        try:
            with open(path, "a", encoding="utf-8") as f:
                f.write(text + "\n")
        except OSError:
            failed = True
        if failed:
            out("- summary_file: not_written")
    return code


NORMAL_STOPS = (None, "budget", "limit")


def main(argv, env=None, out=print, now_fn=utc_now, monotonic=time.monotonic, sleep=time.sleep, open_fn=None):
    """Runs once and returns the exit code: 0 when every row that could be sent was sent (or the budget or the limit of rows
    ended the run), 1 on a failure, 2 for a wrong argument (before anything is read). open_fn: the open function of the
    opener (default: make_opener().open)."""
    env = os.environ if env is None else env
    rec = Record()
    args, bad = _parse(argv)
    if args is None:
        rec.add("refused", "arguments_invalid (%s)" % bad)
        return _finish(rec, 2, env, out)
    code = 1
    scratch = tempfile.mkdtemp(prefix="v2record_")
    rec.add("mode", args.mode)
    run, t0 = None, None
    try:
        rec.add("now_utc", now_fn().isoformat(timespec="seconds"))
        version = args.code_version if _SHA.fullmatch(args.code_version or "") else "unknown"
        rec.add("code_version", version)
        rec.add("start_after", args.start_after)
        git = Git(os.path.abspath(args.workdir), timeout=GIT_TIMEOUT)
        prefill = env.get(SECRET_NAME) if args.mode == "live" else None
        opener = open_fn if open_fn is not None else F.make_opener().open
        run = Run(args.mode, git, now_fn, monotonic, sleep, opener, prefill, version, args.start_after, scratch)
        t0 = run.go()
        rec.add("record.pending", run.pending)
        rec.add("record.changed", run.changed)
        if args.mode == "dry":
            rec.add("record.rows_checked", run.rows_made)
        rec.add("record.sent", run.sent)
        rec.add("record.sent_through", run.sent_through or "-")
        rec.add("record.failed", run.failed or "-")
        rec.add("record.stopped_by", run.stopped_by or "-")
        code = 0 if run.stopped_by in NORMAL_STOPS else 1
    except Exception as error:                  # the type name only: the text of an exception may hold a path or a URL
        rec.add("failed", why(error))
        code = 1
    finally:
        shutil.rmtree(scratch, True)
    if t0 is not None:
        rec.add("record.seconds", "%.2f" % (monotonic() - t0))
    return _finish(rec, code, env, out)
