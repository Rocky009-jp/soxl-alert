"""Reviewer's check 4: read_position on a real Git repository (the real v2_git_store.Git), with files written wrongly in ways
the implementer's tests do not use, and a random fuzz. It must never raise, never show a price in a repr, and give HOLD /
FLAT / MULTIPLE only for a file whose every row is well formed.
usage: check_ledger.py <tested tree> <empty work dir>"""
import datetime as dt, os, random, subprocess, sys
sys.path.insert(0, sys.argv[1])
import v2_position as P
from v2_git_store.git import Git
work = sys.argv[2]
JST = dt.timezone(dt.timedelta(hours=9))
NOW = dt.datetime(2026, 12, 15, 7, 40, tzinfo=JST)
H = ",".join(P.COLUMNS)
def run(*a, data=None):
    return subprocess.run(["git", "-C", work] + list(a), check=True, capture_output=True, input=data).stdout.decode().strip()
subprocess.run(["git", "init", "-q", work], check=True)
def commit(files):
    """A commit whose tree holds `files` ({name: bytes, or ('link', target), or ('dir',)})."""
    lines = []
    for name, v in files.items():
        if isinstance(v, bytes):
            lines.append("100644 blob %s\t%s" % (run("hash-object", "-w", "--stdin", data=v), name))
        elif v[0] == "link":
            lines.append("120000 blob %s\t%s" % (run("hash-object", "-w", "--stdin", data=v[1]), name))
        elif v[0] == "exe":
            lines.append("100755 blob %s\t%s" % (run("hash-object", "-w", "--stdin", data=v[1]), name))
        else:
            sub = run("mktree", data=("100644 blob %s\tx\n" % run("hash-object", "-w", "--stdin", data=b"x")).encode())
            lines.append("040000 tree %s\t%s" % (sub, name))
    tree = run("mktree", data=("\n".join(lines) + "\n").encode())
    env = dict(os.environ, GIT_AUTHOR_NAME="r", GIT_AUTHOR_EMAIL="r@example.invalid", GIT_COMMITTER_NAME="r", GIT_COMMITTER_EMAIL="r@example.invalid")
    return subprocess.run(["git", "-C", work, "commit-tree", tree, "-m", "x"], check=True, capture_output=True, env=env).stdout.decode().strip()
g = Git(work)
def read(data, now=NOW, name="position.csv"):
    files = {"observations.csv": b"x\n"}
    if data is not None:
        files[name] = data if isinstance(data, (bytes, tuple)) else data.encode("utf-8")
    return P.read_position(g, commit(files), now)
OK = "pos-1,avg_cost,25.40,fee_unknown,unknown,,2026-12-14T07:12+09:00"
cases = [
    ("no file", None, "NONE", None),
    ("header only", H + "\n", "NONE", None),
    ("header, blank lines", H + "\n\n  \n,,,,,,\n", "NONE", None),
    ("one row", H + "\n" + OK + "\n", "HOLD", None),
    ("CRLF and BOM", "\ufeff" + H + "\r\n" + OK + "\r\n", "HOLD", None),
    ("no last newline", H + "\n" + OK, "HOLD", None),
    ("spaces around cells", H + "\n" + OK.replace(",", " , ") + "\n", "HOLD", None),
    ("quoted cells", H + '\n"pos-1","avg_cost","25.40","fee_unknown","unknown","","2026-12-14T07:12+09:00"\n', "HOLD", None),
    ("observed_at = now", H + "\n" + OK.replace("2026-12-14T07:12", "2026-12-15T07:40") + "\n", "HOLD", None),
    ("observed_at one minute after now", H + "\n" + OK.replace("2026-12-14T07:12", "2026-12-15T07:41") + "\n", "UNREADABLE", "future_row"),
    ("an old row in the future of nothing, newest wins", H + "\n" + OK + "\npos-2,sold_all,,,,2026-12-14,2026-12-15T07:05+09:00\n", "FLAT", None),
    ("newer row first in the file", H + "\npos-2,sold_all,,,,2026-12-14,2026-12-15T07:05+09:00\n" + OK + "\n", "FLAT", None),
    ("sold then bought again", H + "\npos-2,sold_all,,,,2026-12-10,2026-12-11T07:05+09:00\n" + OK + "\n", "HOLD", None),
    ("multiple", H + "\npos-3,multiple,,,,,2026-12-14T07:00+09:00\n", "MULTIPLE", None),
    ("empty file", "", "UNREADABLE", "not_csv"),
    ("not utf-8", b"\xff\xfe" + H.encode() + b"\n", "UNREADABLE", "not_csv"),
    ("header in capitals", H.upper() + "\n" + OK + "\n", "UNREADABLE", "header"),
    ("the observations header", "record_id,observation_status,observation_role,current_fg_value,observed_at_iso8601,target_us_session_date\n", "UNREADABLE", "header"),
    ("yen-like price with a comma", H + "\npos-1,avg_cost,3,810.50,fee_unknown,unknown,,2026-12-14T07:12+09:00\n", "UNREADABLE", "columns"),
    ("full-width digits", H + "\n" + OK.replace("25.40", "２５.４０") + "\n", "UNREADABLE", "avg_cost_usd"),
    ("price with a dollar sign", H + "\n" + OK.replace("25.40", "$25.40") + "\n", "UNREADABLE", "avg_cost_usd"),
    ("price 25.", H + "\n" + OK.replace("25.40", "25.") + "\n", "UNREADABLE", "avg_cost_usd"),
    ("price .40", H + "\n" + OK.replace("25.40", ".40") + "\n", "UNREADABLE", "avg_cost_usd"),
    ("price 1e2", H + "\n" + OK.replace("25.40", "1e2") + "\n", "UNREADABLE", "avg_cost_usd"),
    ("price 0.0000", H + "\n" + OK.replace("25.40", "0.0000") + "\n", "UNREADABLE", "avg_cost_usd"),
    ("price NaN", H + "\n" + OK.replace("25.40", "NaN") + "\n", "UNREADABLE", "avg_cost_usd"),
    ("time with seconds", H + "\n" + OK.replace("07:12+", "07:12:00+") + "\n", "UNREADABLE", "observed_at"),
    ("time in UTC", H + "\n" + OK.replace("+09:00", "+00:00") + "\n", "UNREADABLE", "observed_at"),
    ("time Z", H + "\n" + OK.replace("+09:00", "Z") + "\n", "UNREADABLE", "observed_at"),
    ("time 25:00", H + "\n" + OK.replace("T07:12", "T25:00") + "\n", "UNREADABLE", "observed_at"),
    ("date 02-30", H + "\n" + OK.replace("2026-12-14", "2026-02-30") + "\n", "UNREADABLE", "observed_at"),
    ("avg_cost with a sold date", H + "\n" + OK.replace(",,2026", ",2026-12-11,2026") + "\n", "UNREADABLE", "sold_date"),
    ("sold_all without a date", H + "\npos-2,sold_all,,,,,2026-12-14T07:05+09:00\n", "UNREADABLE", "sold_date"),
    ("sold_all with 02-30", H + "\npos-2,sold_all,,,,2026-02-30,2026-12-14T07:05+09:00\n", "UNREADABLE", "sold_date"),
    ("sold_all with a price", H + "\npos-2,sold_all,25.40,,,2026-12-11,2026-12-14T07:05+09:00\n", "UNREADABLE", "values"),
    ("multiple with a date", H + "\npos-3,multiple,,,,2026-12-11,2026-12-14T07:00+09:00\n", "UNREADABLE", "sold_date"),
    ("kind in capitals", H + "\n" + OK.replace("avg_cost", "AVG_COST") + "\n", "UNREADABLE", "kind"),
    ("an old bad row under a good new one", H + "\npos-0,avg_cost,abc,fee_unknown,unknown,,2026-12-01T07:12+09:00\n" + OK + "\n", "UNREADABLE", "avg_cost_usd"),
    ("two rows of the same older time", H + "\npos-a,avg_cost,20,fee_unknown,unknown,,2026-12-01T07:12+09:00\npos-b,avg_cost,21,fee_unknown,unknown,,2026-12-01T07:12+09:00\n" + OK + "\n", "HOLD", None),
    ("NUL byte", (H + "\n" + OK + "\n").encode() + b"\x00\n", None, None),
    ("a cell with a line break", H + '\n"pos\n-1",avg_cost,25.40,fee_unknown,unknown,,2026-12-14T07:12+09:00\n', "UNREADABLE", "record_id"),
    ("an unclosed quote", H + '\n"pos-1,avg_cost,25.40,fee_unknown,unknown,,2026-12-14T07:12+09:00\n', "UNREADABLE", None),
    ("a symbolic link", ("link", b"observations.csv"), "UNREADABLE", "not_a_file"),
    ("a directory", ("dir",), "UNREADABLE", "not_a_file"),
    ("an executable file", ("exe", (H + "\n" + OK + "\n").encode()), None, None),
    ("POSITION.CSV only", None, "NONE", None),
]
bad = 0
for name, data, state, reason in cases:
    got = read(data)
    flag = "" if (state is None or (got.state == state and (reason is None or got.reason == reason))) else "   <-- NOT AS EXPECTED"
    bad += bool(flag)
    print("%-45s %-11s %-20s%s" % (name, got.state, got.reason or "-", flag))
print("naive now ->", read(H + "\n" + OK + "\n", now=dt.datetime(2026, 12, 15, 7, 40)).state,
      "| unknown commit ->", P.read_position(g, "0" * 40, NOW).state, P.read_position(g, "zz", NOW).reason,
      "| git=None ->", P.read_position(None, "0" * 40, NOW).state)
# a random fuzz: change bytes of a good file
random.seed(7)
good = (H + "\n" + OK + "\npos-2,sold_all,,,,2026-12-14,2026-12-14T08:00+09:00\npos-3,multiple,,,,,2026-12-13T07:00+09:00\n").encode()
class Mem(object):
    def __init__(self, data): self.data = data
    def tree(self, c): return {"position.csv": ("100644", "blob", "x")}
    def blob(self, c, n): return self.data
counts = {}
for i in range(60000):
    b = bytearray(good)
    for _ in range(random.choice((1, 1, 2, 3))):
        op = random.random(); at = random.randrange(len(b))
        if op < 0.4: b[at] = random.choice(b"0123456789,.-+:T\n\r \"abz\xe3\x00")
        elif op < 0.7: del b[at]
        else: b.insert(at, random.choice(b"0123456789,.-+:T\n\r \"abz\xe3\x00"))
    got = P.read_position(Mem(bytes(b)), "c" * 40, NOW)
    counts[got.state] = counts.get(got.state, 0) + 1
    assert got.state in P.values.POSITION_STATES and "25.4" not in repr(got)
    if got.state == "HOLD":
        assert got.price is not None and got.observed_at <= NOW and got.cost_basis in ("fee_included", "fee_unknown") and got.rounding in ("half_up", "unknown")
print("fuzz 60000:", counts, "| not as expected:", bad)
