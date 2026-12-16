"""The marks of the rows that were sent (design 5, D-3): one file <D>.json per sent row on refs/heads/v2-record of the private
repository, added by one fast-forward commit and one push per row (N-02). A mark holds d, event_hash, sent_at and
code_version only: no secret, form id, entry number or response. The commit message is "v2 record <D>".

Reading: a failure of git is never read as "no marks" (Git.fetch returns None only when the remote certainly has no such
ref); a file that is not a mark is an error, nothing is skipped."""
import json
import re

from v2_git_store import OK, REJECTED, UNCERTAIN, GitError
from v2_git_store.git import REGULAR_MODES

from .rows import RecordError, is_date

REF = "v2-record"
MARK_KEYS = frozenset(["d", "event_hash", "sent_at", "code_version"])
MARKS_UNREADABLE = "record_marks_unreadable"
MARKS_INVALID = "record_marks_invalid"
_NAME = re.compile(r"([0-9]{4}-[0-9]{2}-[0-9]{2})\.json")
_HASH = re.compile(r"[0-9a-f]{64}")
_CODE = re.compile(r"[0-9a-f]{40}|unknown")
_SENT_AT = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
PUSH_WORDS = {REJECTED: "push_rejected", UNCERTAIN: "push_uncertain"}


def mark_name(d):
    return "%s.json" % d


def mark_bytes(d, event_hash, sent_at, code_version):
    """The canonical bytes of one mark (sorted keys, ASCII, one line)."""
    body = {"d": d, "event_hash": event_hash, "sent_at": sent_at, "code_version": code_version}
    return (json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode("ascii")


def read_mark(name, data):
    """(d, event_hash) of one mark file, or RecordError(record_marks_invalid)."""
    found = _NAME.fullmatch(name) if type(name) is str else None
    body = None
    if found is not None and type(data) is bytes:
        try:
            body = json.loads(data.decode("ascii"))
        except (ValueError, UnicodeDecodeError, RecursionError):
            body = None
    ok = (isinstance(body, dict) and set(body) == MARK_KEYS and body["d"] == found.group(1) and is_date(body["d"])
          and type(body["event_hash"]) is str and _HASH.fullmatch(body["event_hash"]) is not None
          and type(body["sent_at"]) is str and _SENT_AT.fullmatch(body["sent_at"]) is not None
          and type(body["code_version"]) is str and _CODE.fullmatch(body["code_version"]) is not None)
    if not ok:
        raise RecordError(MARKS_INVALID, "mark")
    return body["d"], body["event_hash"]


class Marks(object):
    """git: the Git of the work directory (the one of the state checkout). read() must come first; add() builds on the head
    that read() (or the last add) saw."""

    def __init__(self, git, ref=REF):
        self._git, self._ref = git, ref
        self.head = None
        self._read = False

    def __repr__(self):
        return "Marks()"

    def read(self):
        """{D: event_hash} of the marks at the head of the ref; {} only when the remote certainly has no such ref."""
        marks, failed = {}, False
        try:
            self.head = self._git.fetch(self._ref)
            entries = {} if self.head is None else self._git.tree(self.head)
            blobs = {}
            for name, (mode, kind, sha) in entries.items():
                if kind != "blob" or mode not in REGULAR_MODES:
                    blobs[name] = None
                else:
                    blobs[name] = self._git.blob_of(sha)
        except GitError:
            failed = True
        if failed:
            raise RecordError(MARKS_UNREADABLE, "marks")
        for name, data in blobs.items():
            d, event_hash = read_mark(name, data)
            marks[d] = event_hash
        self._read = True
        return marks

    def add(self, d, event_hash, sent_at, code_version, when):
        """One commit that adds <D>.json (never replaces) on the head, and one push. Returns None when the remote took it,
        otherwise a fixed word (push_rejected, push_uncertain, git_failed, mark_exists)."""
        if not self._read:
            raise RecordError(MARKS_UNREADABLE, "order")
        data = mark_bytes(d, event_hash, sent_at, code_version)
        commit, how, failed = None, None, False
        try:
            commit = self._git.commit_with(self.head, mark_name(d), data, "v2 record " + d, when, replace=False)
            if commit is not None:
                how = self._git.push(commit, self._ref)
        except GitError:
            failed = True
        if failed:
            return "git_failed"
        if commit is None:
            return "mark_exists"
        if how != OK:
            return PUSH_WORDS.get(how, "push_uncertain")
        self.head = commit
        return None
