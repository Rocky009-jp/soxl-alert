"""How the reads grow: marks (one per trading day) and the outbox snapshot (about two files per day)."""
import sys, os, subprocess, tempfile, time, datetime as dt, shutil
sys.path.insert(0, sys.argv[1])
from v2_git_store import Git
from v2_record.marks import Marks, mark_bytes, mark_name
from v2_record import entry as E
base = tempfile.mkdtemp(prefix="rev_scale_")
bare, work = os.path.join(base, "r.git"), os.path.join(base, "w")
subprocess.run(["git", "init", "-q", "--bare", bare], check=True); os.mkdir(work)
subprocess.run(["git", "init", "-q"], cwd=work, check=True); subprocess.run(["git", "remote", "add", "origin", bare], cwd=work, check=True)
def plant(ref, files):
    listing = b""
    for name, data in sorted(files.items()):
        sha = subprocess.run(["git", "hash-object", "-w", "--stdin"], cwd=bare, input=data, capture_output=True, check=True).stdout.strip()
        listing += b"100644 blob " + sha + b"\t" + name.encode() + b"\0"
    tree = subprocess.run(["git", "mktree", "-z"], cwd=bare, input=listing, capture_output=True, check=True).stdout.strip().decode()
    c = subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x@invalid", "commit-tree", tree, "-m", "x"], cwd=bare, capture_output=True, check=True).stdout.strip().decode()
    subprocess.run(["git", "update-ref", "refs/heads/" + ref, c], cwd=bare, check=True)
for n in (30, 250, 750):
    day0 = dt.date(2026, 11, 6)
    days = [(day0 + dt.timedelta(days=i)).isoformat() for i in range(n)]
    plant("v2-record", {mark_name(d): mark_bytes(d, "a" * 64, "2026-12-16T00:00:00Z", "1" * 40) for d in days})
    files = {"v2-outbox-init": b"v2-outbox\n"}
    for d in days:
        files[d + "-morning.claim.json"] = b"{}"; files[d + "-morning.result.json"] = b"{}"
    plant("v2-outbox", files)
    git = Git(work, timeout=20)
    t = time.monotonic(); got = Marks(git).read(); a = time.monotonic() - t
    scratch = tempfile.mkdtemp(dir=base)
    t = time.monotonic(); E.outbox_snapshot(git, "v2-outbox", scratch); b = time.monotonic() - t
    print("days %4d: marks read %.2fs (%d marks) | outbox snapshot %.2fs (%d files)" % (n, a, len(got), b, len(files)))
shutil.rmtree(base, True)
