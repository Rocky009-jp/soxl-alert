#!/bin/bash
# usage: runrest.sh <python> <repo> <suite>...   (the same as runall.sh, only the named suites)
PY=$1; REPO=$2; shift 2
cd "$REPO" || exit 9
export PYTHONDONTWRITEBYTECODE=1
for d in "$@"; do
  out=$($PY -B -W error::ResourceWarning -m unittest discover -s tests/$d -p 'test_*.py' 2>&1); rc=$?
  n=$(echo "$out" | grep -E "^Ran " | tail -1 | awk '{print $2}'); res=$(echo "$out" | grep -E "^(OK|FAILED)" | tail -1)
  echo "$d ran=$n rc=$rc $res"; [ $rc -ne 0 ] && echo "$out" | tail -40
done
