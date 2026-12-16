"""Independent defect injection for the plain-notice review. Usage: mutate.py <src_tree> <work_dir> <python>"""
import json, os, shutil, subprocess, sys, time
SRC, WORK, PY = sys.argv[1], sys.argv[2], sys.argv[3]
D, C = "v2_core/display.py", "v2_notify/compose.py"
M = [
 ("R00 control (comment only)", D, "SEPARATOR = \"────────\"", "SEPARATOR = \"────────\"  # control"),
 ("R02 ready line from the state before D", D, "_ready_line(result.next_state)", "_ready_line(type('S', (), {'armed': result.effective_armed, 'streak': result.effective_streak})())"),
 ("R06 detail: UNCONFIRMED written as 成立", D, "return \"%s：参考・未確認（%s）\" % (label, _plain_why(rule))", "return \"%s：成立（%s）\" % (label, _plain_why(rule))"),
 ("R11 gap note loses the sessions", "v2_daily_run/run.py", "直前までのF&Gの記録が途切れていました（記録の無いセッション: %s）。\"\n                         % (day.d, _days(day.skipped_sessions)))", "直前までのF&Gの記録が途切れていました（記録の無いセッション: %s）。\"\n                         % (day.d, \"\"))"),
 ("R18 after: armed from before, streak from after", D, "% (state[result.next_state.armed], result.next_state.streak)", "% (state[result.effective_armed], result.next_state.streak)"),
 ("R19 after: streak from before, armed from after", D, "% (state[result.next_state.armed], result.next_state.streak)", "% (state[result.next_state.armed], result.effective_streak)"),
 ("R20 after shown only when the state changed", D, "if result.decision is not None and result.next_state is not None:", "if result.decision is not None and result.next_state is not None and result.next_state.streak != result.effective_streak:"),
 ("R21 F&G-less day: the before value dropped too", D, "    lines.append(ready)\n", "    lines.append(ready if result.decision is not None else \"・合図の準備：記録なし\")\n"),
]
SUITES = ["v2_notice", "v2_notify"]
results = []
for item in M:
    name, path, pairs = item[0], item[1], list(zip(item[2::2], item[3::2]))
    tree = os.path.join(WORK, "t")
    shutil.rmtree(tree, ignore_errors=True)
    shutil.copytree(SRC, tree, ignore=shutil.ignore_patterns(".git"))
    p = os.path.join(tree, path)
    s = open(p, encoding="utf-8").read()
    bad = None
    for old, new in pairs:
        if s.count(old) != 1:
            bad = s.count(old); break
        s = s.replace(old, new)
    if bad is not None:
        results.append({"name": name, "status": "NOT_APPLIED(%d)" % bad}); print(name, "NOT_APPLIED", bad); continue
    open(p, "w", encoding="utf-8").write(s)
    failed = []
    t0 = time.time()
    for suite in SUITES:
        r = subprocess.run([PY, "-B", "-m", "unittest", "discover", "-s", "tests/" + suite, "-p", "test_*.py"], cwd=tree,
                           capture_output=True, text=True, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        if r.returncode != 0:
            fails = [l for l in r.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:"))]
            failed.append({"suite": suite, "n": len(fails), "first": fails[:3]})
    st = "DETECTED" if failed else "SURVIVED"
    results.append({"name": name, "status": st, "failed": failed, "sec": round(time.time() - t0, 1)})
    print(name, st, [(f["suite"], f["n"]) for f in failed], flush=True)
json.dump(results, open(os.path.join(WORK, "mutation_results_n01.json"), "w"), ensure_ascii=False, indent=1)
