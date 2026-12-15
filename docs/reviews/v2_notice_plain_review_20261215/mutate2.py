"""Independent defect injection for the plain-notice review. Usage: mutate.py <src_tree> <work_dir> <python>"""
import json, os, shutil, subprocess, sys, time
SRC, WORK, PY = sys.argv[1], sys.argv[2], sys.argv[3]
D, C = "v2_core/display.py", "v2_notify/compose.py"
M = [
 ("R11 gap note loses the sessions", "v2_daily_run/run.py", "直前までのF&Gの記録が途切れていました（記録の無いセッション: %s）。\"\n                         % (day.d, _days(day.skipped_sessions)))", "直前までのF&Gの記録が途切れていました（記録の無いセッション: %s）。\"\n                         % (day.d, \"\"))"),
 ("R17 MORNING notice drops the notes of run_morning", C, "lines = [plain.heading] + list(plain.body) + list(plain.notes)", "lines = [plain.heading] + list(plain.body)"),
]
SUITES = ["v2_notice", "v2_notify", "v2_ratio", "v2_daily_run"]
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
json.dump(results, open(os.path.join(WORK, "mutation_results_2.json"), "w"), ensure_ascii=False, indent=1)
