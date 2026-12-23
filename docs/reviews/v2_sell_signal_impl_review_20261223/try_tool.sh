#!/bin/bash
# Reviewer's check 7: add_position.py against a synthetic bare remote (never the private repository). usage: try_tool.sh <tested tree> <tool> <work dir>
TREE=$1; TOOL=$2; W=$3; PY=python3.12
set -u
cd "$W" && git init -q --bare remote.git && git init -q seed && cd seed
git config user.name r; git config user.email r@example.invalid
git checkout -q -b v2-ledger
printf 'record_id,observation_status,observation_role,current_fg_value,observed_at_iso8601,target_us_session_date\n' > observations.csv
git add . && git commit -q -m ledger && git push -q ../remote.git v2-ledger
git checkout -q --orphan v2-market && git rm -q -rf . 
PYTHONDONTWRITEBYTECODE=1 $PY -B -I - "$TREE" <<'PY'
import sys
sys.path.insert(0, sys.argv[1])
from v2_inputs.market import snapshot_bytes
from v2_inputs import SYMBOLS, PREHISTORY_START
days = [PREHISTORY_START, "2026-12-21", "2026-12-22"]
open("market.json", "wb").write(snapshot_bytes("2026-12-22", {s: {d: (30.709999084472656, 30.5) for d in days} for s in SYMBOLS}))
PY
git add . && git commit -q -m market && git push -q ../remote.git v2-market
cd "$W" && git clone -q remote.git clone 2>/dev/null; cd clone && git remote -v | head -1
run() { echo "--- $*"; PYTHONDONTWRITEBYTECODE=1 $PY -B -I "$TOOL" --code "$TREE" --repo "$W/clone" "$@" 2>&1 | tail -6; echo "exit=${PIPESTATUS[0]}"; }
run --observed 2026-12-22T07:12+09:00 --avg-cost 25.40
echo "remote has position.csv after a run without --push: $(git -C "$W/remote.git" ls-tree --name-only v2-ledger | tr '\n' ' ')"
run --observed 2026-12-22T07:12+09:00 --avg-cost 25.40 --push
run --observed 2026-12-22T07:12+09:00 --avg-cost 26.00 --push
run --observed 2026-12-21T07:00+09:00 --avg-cost 26.00 --push
run --observed 2026-12-22T08:00+09:00 --avg-cost 3,810 --push
run --observed 2026-12-22T08:00+09:00 --avg-cost 25.401 --fee-included --half-up --push
run --observed 2026-12-23T07:05+09:00 --sold-all --push
run --observed 2026-12-23T07:06+09:00 --sold-all --sold-date 2026-12-25 --push
run --observed 2026-12-23T07:07+09:00 --sold-all --sold-date 2026-12-28 --push
run --observed 2026-12-23T07:08+09:00 --multiple --push
run --observed 2030-01-01T07:08+09:00 --multiple --push
echo "=== remote position.csv"; git -C "$W/remote.git" show v2-ledger:position.csv; git -C "$W/remote.git" log --format='%an %s' v2-ledger | head -8
echo "observations.csv kept: $(git -C "$W/remote.git" show v2-ledger:observations.csv | wc -l) line(s)"
