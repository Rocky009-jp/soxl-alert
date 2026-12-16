"""Reviewer's independent fault injection for v2_record (not the implementer's 52). One text of one file is changed in a copy of
the tested tree and the named test modules of tests/v2_record are run. usage: mutate_rev.py <tree> <out.json> <workers> <python>"""
import concurrent.futures, json, os, shutil, subprocess, sys, tempfile

BLOCK_OLD = '''            word = F.post(self.open_fn, config.url, config.body(values))
            if word is not None:
                raise Stop("post", word)
            word = marks.add(d, event["event_hash"], self.now_fn().strftime("%Y-%m-%dT%H:%M:%SZ"), self.code_version,
                             self.now_fn())
            if word is not None:
                raise Stop("push", word)
'''
BLOCK_NEW = '''            word = marks.add(d, event["event_hash"], self.now_fn().strftime("%Y-%m-%dT%H:%M:%SZ"), self.code_version,
                             self.now_fn())
            if word is not None:
                raise Stop("push", word)
            word = F.post(self.open_fn, config.url, config.body(values))
            if word is not None:
                raise Stop("post", word)
'''
MUTANTS = [
    ("X01", "rows.py", "    if run_class == REFERENCE_UNCONFIRMED:\n        today = TODAY_UNCONFIRMED % ratio", "    if False:\n        today = TODAY_UNCONFIRMED % ratio", "01 04", "unconfirmed day gets the buy sentence"),
    ("X02", "rows.py", r'(\.[0-9]{6})?Z")', r'Z")', "01 04", "a stored time with microseconds is refused"),
    ("X03", "rows.py", '"rsi": cents(_get(row, "rsi", "row")), "rsi_prev": cents(_get(row, "prev_rsi", "row"))', '"rsi": cents(_get(row, "prev_rsi", "row")), "rsi_prev": cents(_get(row, "rsi", "row"))', "01 04", "rsi and previous rsi swapped"),
    ("X04", "rows.py", '"sma200": cents(_get(row, "sma", "row"))', '"sma200": cents(_get(row, "soxx", "row"))', "01 04", "sma200 shows soxx"),
    ("X05", "rows.py", 'armed = _get(state, "armed", "armed")', 'armed = event["transition_result"]["effective_armed"]', "01 04", "armed before D instead of after D"),
    ("X06", "rows.py", 'streak = _get(state, "streak", "streak")', 'streak = event["transition_result"]["effective_streak"]', "01 04", "streak before D instead of after D"),
    ("X07", "rows.py", '    if "SENT" in statuses:', '    if "SENT" in statuses and "UNKNOWN" not in statuses and "DAMAGED" not in statuses:', "01 04", "UNKNOWN wins over a SENT resend"),
    ("X08", "rows.py", 'by_d[event["d"]] = event', 'by_d.setdefault(event["d"], event)', "01 05 04", "first of two effective APPLY of one D (J-11)"),
    ("X09", "rows.py", 'if not isinstance(row, dict) or row.get("date") != d:', 'if not isinstance(row, dict):', "01", "row of another date accepted"),
    ("X10", "form.py", 'strict_parsing=bool(parts.query)', 'strict_parsing=False', "02", "loose query parsing"),
    ("X11", "form.py", '        if name in names:\n            raise _invalid("entry_repeated")\n', '', "02", "one entry for two keys accepted"),
    ("X12", "form.py", 'if _ENTRY.fullmatch(name) is None:', 'if False:', "02", "entry.<not digits> accepted"),
    ("X13", "form.py", '    if isinstance(error, TimeoutError):                    # socket.timeout', '    if False:                    # socket.timeout', "02 04", "a bare timeout is not 'timeout'"),
    ("X14", "form.py", "        raise _invalid(\"missing\")\n    text = text.strip()\n", "        raise _invalid(\"missing\")\n", "02", "a pasted trailing newline refuses the secret"),
    ("X15", "form.py", '/forms/d/e/%s/formResponse" % (HOST, self._form_id)', '/forms/d/e/%s/viewform" % (HOST, self._form_id)', "02 04", "POST to viewform"),
    ("X16", "form.py", 'if not text.isascii() or not text.isprintable() or any(c.isspace() for c in text):', 'if False:', "02", "non-ASCII / inner space accepted"),
    ("X17", "marks.py", 'when, replace=False)', 'when, replace=True)', "04 06", "a mark may replace an existing one (J-12)"),
    ("X18", "marks.py", '                    blobs[name] = None\n', '                    pass\n', "04", "a non-file entry on v2-record is skipped"),
    ("X19", "marks.py", 'and body["d"] == found.group(1) and is_date(body["d"])', 'and is_date(body["d"])', "04", "mark file name and its d may differ"),
    ("X20", "marks.py", '          and type(body["event_hash"]) is str and _HASH.fullmatch(body["event_hash"]) is not None\n', '', "04", "mark event_hash unchecked"),
    ("X21", "entry.py", 'if d > self.start_after and (d not in applies', 'if (d not in applies', "04 05", "changed counts marks at or before the boundary"),
    ("X22", "entry.py", '(d not in applies or applies[d]["event_hash"] != h)', '(d in applies and applies[d]["event_hash"] != h)', "04 05", "a marked D without APPLY not counted (J-07)"),
    ("X23", "entry.py", 'return {d: v[0] for d, v in rows["SOXL"].items()}', 'return {d: v[1] for d, v in rows["SOXL"].items()}', "04 05", "SOXL adjusted close instead of close"),
    ("X24", "entry.py", 'row_values(event, soxl.get(d), notice_of(outbox, d))', 'row_values(event, soxl.get(max(soxl)), notice_of(outbox, d))', "04 05", "latest SOXL close for every row"),
    ("X25", "entry.py", 'word = marks.add(d, event["event_hash"],', 'word = marks.add(d, event["input_hash"],', "04 05", "mark holds input_hash"),
    ("X26", "entry.py", 'version = args.code_version if _SHA.fullmatch(args.code_version or "") else "unknown"', 'version = args.code_version or "unknown"', "04 06 07", "code version unchecked"),
    ("X27", "entry.py", 'if kind != "blob" or mode not in REGULAR_MODES or not valid_name(name):', 'if kind != "blob" or mode not in REGULAR_MODES:', "04", "outbox file name unchecked"),
    ("X28", "entry.py", '    if failed:\n        raise Stop("outbox", "record_outbox_unreadable")\n    return notice_word(statuses)', '    return notice_word([] if failed else statuses)', "04", "a NotifyError of the outbox reads as not sent"),
    ("X29", "entry.py", BLOCK_OLD, BLOCK_NEW, "04", "mark before send"),
    ("X30", "entry.py", 'if self.monotonic() - t0 >= BUDGET:', 'if self.monotonic() - t0 > BUDGET:', "04", "budget boundary"),
    ("X31", "entry.py", 'pending = sorted(d for d in applies if d not in marked)', 'pending = sorted((d for d in applies if d not in marked), reverse=True)', "04", "newest first"),
    ("X32", "form.py", '        return None\n\n\ndef make_opener', '        return None if code in (302, 303, 307) else super().redirect_request(req, fp, code, msg, headers, newurl)\n\n\ndef make_opener', "03", "301 / 308 followed"),
    ("X33", "entry.py", '            if i:\n                self.sleep(PAUSE)\n            if self.monotonic() - t0 >= BUDGET:\n                raise Stop("budget", None)\n', '            if self.monotonic() - t0 >= BUDGET:\n                raise Stop("budget", None)\n            if i:\n                self.sleep(PAUSE)\n', "04", "budget checked before the pause"),
    ("X34", "entry.py", '        t0 = self.monotonic()\n        try:\n            self._go(t0)', '        t0 = self.monotonic()\n        try:\n            self._go(None)', "04", "(control) crash"),
    ("X35", "marks.py", '            self.head = self._git.fetch(self._ref)\n', '            self.head = self._git.fetch(self._ref)\n            self._git.run(["update-ref", "refs/heads/%s" % self._ref, self.head or ("0" * 40)])\n', "04", "a local branch is written in the work directory"),
    ("X36", "entry.py", '    for name in ("--mode", "--workdir", "--code-version", "--start-after"):', '    for name in ("--mode", "--workdir", "--code-version", "--start-after", "--other"):', "04", "an unknown argument accepted"),
]

def run_one(tree, py, m):
    mid, name, old, new, mods, what = m
    work = tempfile.mkdtemp(prefix="rmut_%s_" % mid, dir="/tmp/rev/mut")
    try:
        for item in os.listdir(tree):
            if item == ".git":
                continue
            src = os.path.join(tree, item)
            (shutil.copytree if os.path.isdir(src) else shutil.copy2)(src, os.path.join(work, item))
        path = os.path.join(work, "v2_record", name)
        text = open(path, encoding="utf-8").read()
        if text.count(old) != 1:
            return {"id": mid, "what": what, "status": "NOT_APPLIED", "count": text.count(old)}
        open(path, "w", encoding="utf-8").write(text.replace(old, new))
        failed = []
        for mod in mods.split():
            p = subprocess.run([py, "-B", "-W", "error::ResourceWarning", "-m", "unittest", "discover", "-s", "tests/v2_record",
                                "-p", "test_rec_%s_*.py" % mod], cwd=work, capture_output=True, text=True, timeout=2400,
                               env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
            if p.returncode != 0:
                lines = [l for l in p.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:"))]
                failed.append({"module": mod, "n": len(lines), "first": lines[:3]})
        return {"id": mid, "file": name, "what": what, "status": "DETECTED" if failed else "SURVIVED", "by": failed}
    finally:
        shutil.rmtree(work, True)

def main():
    tree, out, workers, py = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
    only = sys.argv[5].split(",") if len(sys.argv) > 5 else None
    os.makedirs("/tmp/rev/mut", exist_ok=True)
    chosen = [m for m in MUTANTS if only is None or m[0] in only]
    with concurrent.futures.ThreadPoolExecutor(workers) as pool:
        results = list(pool.map(lambda m: run_one(tree, py, m), chosen))
    json.dump(results, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for r in results:
        print(r["id"], r["status"], " ".join("%s(%d)" % (b["module"], b["n"]) for b in r.get("by", [])), "|", r["what"])
    print("detected %d / %d" % (sum(r["status"] == "DETECTED" for r in results), len(results)))

main()
