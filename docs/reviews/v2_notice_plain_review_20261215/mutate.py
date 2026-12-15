"""Independent defect injection for the plain-notice review. Usage: mutate.py <src_tree> <work_dir> <python>"""
import json, os, shutil, subprocess, sys, time
SRC, WORK, PY = sys.argv[1], sys.argv[2], sys.argv[3]
D, C = "v2_core/display.py", "v2_notify/compose.py"
M = [
 ("R00 control (comment only)", D, "SEPARATOR = \"────────\"", "SEPARATOR = \"────────\"  # control"),
 ("R01 ready line: streak shown one more", D, "（今は%d日／3日）。\" % state.streak", "（今は%d日／3日）。\" % (state.streak + 1)"),
 ("R02 ready line from the state before D", D, "_ready_line(result.next_state)", "_ready_line(type('S', (), {'armed': result.effective_armed, 'streak': result.effective_streak})())"),
 ("R03 25-29 reasons: armed-false checked before not-a-rise", D,
  "        if \"not_a_rise_prev_normal_raw\" in nm.reasons:\n            return \"理由：通常買いの条件は前のセッションから続いており、合図は条件が揃った最初の日だけです。\"\n        if \"armed_confirmed_false\" in nm.reasons:",
  "        if \"armed_confirmed_false\" in nm.reasons and \"not_a_rise_prev_normal_raw\" not in nm.reasons:\n            return \"理由：市場側の条件は揃っていますが、F&Gが30以上の日がまだ3日続いていないため、通常買いの合図は出ません。\"\n        if \"armed_confirmed_false\" in nm.reasons:\n            return \"理由：通常買いの条件は前のセッションから続いており、合図は条件が揃った最初の日だけです。\"\n        if False:"),
 ("R04 F&G table: no unconfirmed mark", D, "mark = \"（参考・未確認）\" if rule.may_be_unconfirmed else \"\"", "mark = \"\""),
 ("R05 unconfirmed reason of NORMAL uses the EXFEAR words", D, "    if rule.name == \"EXFEAR\":\n        reason = \"理由：F&G %s は極端恐怖の帯ですが", "    if rule.name in (\"EXFEAR\", \"NORMAL\"):\n        reason = \"理由：F&G %s は極端恐怖の帯ですが"),
 ("R06 detail: UNCONFIRMED written as 成立", D, "return \"%s：参考・未確認（%s）\" % (label, _plain_why(rule))", "return \"%s：成立（%s）\" % (label, _plain_why(rule))"),
 ("R07 missing-record lines and after-open note below the separator", C,
  "        lines += _missing_lines(report, only_without_gap=True)\n",
  "        lines.append(SEPARATOR)\n        lines += plain.detail\n        lines += _missing_lines(report, only_without_gap=True)\n",
  "        lines.append(SEPARATOR)\n        lines += plain.detail\n        return Notice(MORNING",
  "        return Notice(MORNING"),
 ("R08 F&G-less no-signal morning gets the table", D, "if result.decision is None and result.run_class is RunClass.WAITING_FG:", "if result.decision is None:"),
 ("R09 ERROR without a target shows the UTC date as a session", C, "lines = [_heading(d, d_is_target), HALT_TODAY", "lines = [_heading(d, True), HALT_TODAY"),
 ("R10 DATA_ERROR gets the conflict today line", D, "if result.run_class is RunClass.CONFLICT:", "if result.run_class in (RunClass.CONFLICT, RunClass.DATA_ERROR):"),
 ("R11 gap note loses the sessions", "v2_daily_run/run.py", "% (day.d, _days(day.skipped_sessions)))", "% (day.d, \"\"))"),
 ("R12 close rounded down", D, "rounding=ROUND_HALF_UP))", "rounding=ROUND_FLOOR))"),
 ("R13 b* from the rounded close", D, "% (bstar(result.soxl_close, meta.get(\"soxl_close_definition\")), _cents(result.soxl_close)))", "% (bstar(Decimal(_cents(result.soxl_close)), meta.get(\"soxl_close_definition\")), _cents(result.soxl_close)))"),
 ("R14 detail loses the gap line", D, "    if result.gap:\n        lines.append(\"・前日までの記録が途切れたため", "    if False:\n        lines.append(\"・前日までの記録が途切れたため"),
 ("R15 trend row without the condition tail", D, "pending(tr, \"（条件つき。0株か再参加かは手元で）\")", "pending(tr)"),
 ("R16 HALT notes dropped for publish_conflict", C, "_UNSURE_CODES = (PUBLISH_UNCERTAIN, PUBLISH_CONFLICT)", "_UNSURE_CODES = (PUBLISH_UNCERTAIN,)"),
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
json.dump(results, open(os.path.join(WORK, "mutation_results.json"), "w"), ensure_ascii=False, indent=1)
