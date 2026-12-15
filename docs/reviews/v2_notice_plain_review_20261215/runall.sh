#!/bin/bash
# usage: runall.sh <python> <repo>
PY=$1; REPO=$2
cd "$REPO" || exit 9
export PYTHONDONTWRITEBYTECODE=1
total=0; bad=0
for d in $(ls tests); do
  [ -d tests/$d ] || continue
  out=$($PY -B -W error::ResourceWarning -m unittest discover -s tests/$d -p 'test_*.py' 2>&1); rc=$?
  n=$(echo "$out" | grep -E "^Ran " | tail -1 | awk '{print $2}'); res=$(echo "$out" | grep -E "^(OK|FAILED)" | tail -1)
  echo "$d ran=$n rc=$rc $res"; total=$((total+${n:-0})); [ $rc -ne 0 ] && { bad=$((bad+1)); echo "$out" | tail -40; }
done
echo "TOTAL ran=$total failing_dirs=$bad"
