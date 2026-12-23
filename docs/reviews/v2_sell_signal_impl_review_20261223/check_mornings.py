"""Reviewer's check 5: whole mornings through morning_job (real local history and outbox of the S4-B test helpers).
usage: check_mornings.py <tested tree>"""
import datetime as dt, hashlib, os, sys, unittest
from decimal import Decimal
root = sys.argv[1]
for p in (root, os.path.join(root, "tests", "v2_notify")):
    sys.path.insert(0, p)
import s4b_helpers as H
import v2_notify as N
import v2_position as P
D, S = H.D, H.S
SEP = "────────"
out = []

class Mem(object):
    def __init__(self, text): self.text = text
    def tree(self, c): return {} if self.text is None else {"position.csv": ("100644", "blob", "x")}
    def blob(self, c, n): return self.text.encode()
HEAD = ",".join(P.COLUMNS) + "\n"
def pos(now, body):
    return P.read_position(Mem(None if body is None else HEAD + body), "c" * 40, now)
def row(price, at="2026-01-05T07:12+09:00", rid="a1"):
    return "%s,avg_cost,%s,fee_unknown,unknown,,%s\n" % (rid, price, at)

class Check(H.Case):
    def runTest(self): pass
    def files(self, top):
        got = {}
        for base, _d, names in os.walk(top):
            for name in names:
                rel = os.path.relpath(os.path.join(base, name), top)
                got[rel] = hashlib.sha256(H.bread(top, rel)).hexdigest()
        return got
    def go(self, position, close=Decimal("30.709999084472656"), definition=None, log=None, fresh=True, decide=(1, 2, 3)):
        if fresh:
            self.setUp(); S.decide(self.w, list(decide))
        series = H.OddSeries(list(self.w.series.rows.values()), close, definition)
        kw = {} if position is None else {"position": position}
        return N.morning_job(self.store(), self.outbox(), self.sender, H.now_at(D[3]), series, self.w.sessions, self.w.ledger,
                             sell_log=log, **kw)

c = Check()
now = H.now_at(D[3])
# (a) the text without a position against the text with "no file": by position, not as a set of lines
r0 = c.go(None); base = c.sender.texts[-1].split("\n"); hist0 = c.files(c.hroot)
r1 = c.go(pos(now, None)); none = c.sender.texts[-1].split("\n")
cut = base.index(SEP)
want = base[:cut] + ["売りのサイン：平均単価の報告が無いため判定していません"] + base[cut:] + ["・売りのサイン（P20）：平均単価の報告がありません"]
out.append(("a: no file adds one line before the notes/separator and one at the very end, nothing else moves", none == want))
out.append(("a: the detail of the old notice says where the sale is judged", any("本人の判定は上の『売りのサイン』の行です" in t for t in base)))
print("   note: without a position object the notice has no sale line, yet its detail points at one:", not any(t.startswith("売りのサイン") for t in base))

# (b) every state: the same history bytes, the same outbox names, exit 0; the lines of the buy side stay in order
cases = {"MET": row("25.40"), "BOUNDARY": row("25.59"), "NOT_MET": row("40.00"), "FLAT": "a1,sold_all,,,,2026-01-05,2026-01-05T07:12+09:00\n",
         "MULTIPLE": "a1,multiple,,,,,2026-01-05T07:12+09:00\n", "UNREADABLE": "a,b\n", "NONE": ""}
for state, body in cases.items():
    log = []
    r = c.go(pos(now, body), log=log)
    text = c.sender.texts[-1].split("\n")
    same = (c.files(c.hroot) == hist0 and r.exit_code == 0 and (r.run_outcome, r.kind, r.d, r.delivery, r.send_status) ==
            (r0.run_outcome, r0.kind, r0.d, r0.delivery, r0.send_status) and log == [state])
    rest = [t for t in text if t in base[1:]]                    # the old lines except the heading, in the new order
    kept = rest == ([t for t in base[1:] if t in text])
    if state in ("MET", "BOUNDARY"):
        kept = kept and text[1].startswith("▶ **今日すること：") and "売る場合は" in text[1] and sum(t.startswith("▶ **") for t in text) == 1 \
            and text[5].startswith("買いの側：") and base[1][len("▶ **今日すること："):-2] in text[5]
    else:
        kept = kept and text[:cut] == base[:cut] and text[cut].startswith("売りのサイン：") and text[cut + 1:-1] == base[cut:]
    out.append(("b: %s leaves the history, the outbox key, the delivery and the exit code alone" % state, same))
    out.append(("b: %s keeps every line of the buy side in its order" % state, kept))

# (c) the second run of the morning after a new report: nothing is sent, nothing is judged again
c.go(pos(now, row("40.00")))
first = list(c.sender.texts)
r = c.go(pos(now, row("40.00") + row("25.40", "2026-01-05T08:00+09:00", "a2")), fresh=False)
out.append(("c: a second run with a newer report sends nothing (%s, exit %s)" % (r.delivery, r.exit_code),
            c.sender.texts == first and r.delivery == "SKIPPED_CLAIMED" and r.exit_code == 0))

# (d) a close that is missing or of another definition; a position that is not a Position
for name, kw in (("no close", {"close": None}), ("another definition of the close", {"definition": "adj_close_total_return"})):
    log = []
    try:
        r = c.go(pos(now, row("25.40")), log=log, **kw)
        text = c.sender.texts[-1].split("\n")
        said = [t for t in text if "売りのサイン" in t and "b*" not in t]
        out.append(("d: %s -> %s %s %s" % (name, r.run_outcome, log, said), r.exit_code in (0, 1) and "MET" not in log and not any("到達" in t for t in said)))
    except Exception as e:
        out.append(("d: %s raised %s" % (name, type(e).__name__), False))
log = []
r = c.go("not a position", log=log)
text = c.sender.texts[-1].split("\n")
out.append(("d: a wrong position object -> %s, the notice still goes out (exit %s)" % (log, r.exit_code),
            r.exit_code == 0 and log == ["NOT_JUDGED"] and "売りのサイン：今朝は判定していません" in text))

# (e) a HALT morning with a MET position: no sale above
c.setUp(); c.w = H.P.World(0, unconfirmed=(D[3],)); S.decide(c.w, [1, 2])
log = []
r = N.morning_job(c.store(), c.outbox(), c.sender, now, H.OddSeries(list(c.w.series.rows.values()), Decimal("30.71")), c.w.sessions,
                  c.w.ledger, position=pos(now, row("25.40")), sell_log=log)
text = c.sender.texts[-1]
out.append(("e: a HALT morning with a position that would be MET says no sale (%s, exit %s)" % (log, r.exit_code),
            "到達" not in text and "25.40" not in text and text.endswith("・売りのサイン：今朝は判定していません") and log == ["NOT_JUDGED"]))
bad = 0
for name, ok in out:
    bad += not ok
    print("%s  %s" % ("ok  " if ok else "FAIL", name))
print("failed:", bad)
