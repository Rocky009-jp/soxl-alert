"""Reviewer's independent fault injection for the sell signal (not the implementer's 51). One text of one file is changed in
a copy of the tested tree; tests/v2_sell 01..05 and tests/v2_notice are run. usage: mutate_rev.py <tree> <out.json> <workers> <python>"""
import concurrent.futures, json, os, shutil, subprocess, sys, tempfile

J, L, V = "v2_position/judge.py", "v2_position/ledger.py", "v2_position/values.py"
JOB, C, E, DSP, RV = "v2_notify/job.py", "v2_notify/compose.py", "v2_run/entry.py", "v2_core/display.py", "v2_daily_run/values.py"
MUTANTS = [
    ("X01", J, "else Decimal(str(close))", "else Decimal(close)", "a float close is read as its binary value, not its text"),
    ("X02", J, "close=str(c.quantize(_CENT, rounding=ROUND_HALF_UP))", "close=str(c.quantize(_CENT, rounding=ROUND_FLOOR))", "the shown close is cut off (30.70 for 30.7099...)"),
    ("X03", J, "if c < LOWEST * b or c > HIGHEST * b:", "if c < LOWEST * b:", "no upper end of the digit check"),
    ("X04", J, "sold = None if position.sold_date is None else _label(position.sold_date)", "sold = None if position.sold_date is None else _label(position.observed_at.date().isoformat())", "FLAT shows the day of the report, not of the sale"),
    ("X05", J, 'return "%d/%d %02d:%02d" % (when.month, when.day, when.hour, when.minute)', 'return "%d/%d %d:%02d" % (when.month, when.day, when.hour, when.minute)', "the hour of the report loses its zero"),
    ("X06", J, "if c is None or target_d is None:", "if c is None:", "a morning without D is judged"),
    ("X07", L, 'text = data.decode("utf-8-sig")', 'text = data.decode("utf-8")', "a byte order mark makes the file unreadable"),
    ("X08", L, '        _need(sold == "", "sold_date")\n        return Position(HOLD,', '        return Position(HOLD,', "an avg_cost row may hold a sold date"),
    ("X09", L, '    _need(price == "" and basis == "" and rounding == "", "values")\n', '', "a sold_all row may hold a price"),
    ("X10", L, "body = [row for row in reader if any(cell.strip() for cell in row)]", "body = [row for row in reader if row]", "a row of blank cells is a wrong row"),
    ("X11", L, '    _need(_ID.fullmatch(record_id) is not None, "record_id")\n', '', "any record_id"),
    ("X12", L, '    _need(_TIME.fullmatch(text) is not None, "observed_at")\n', '', "any ISO time (seconds, another offset, no offset)"),
    ("X13", L, "record_id, kind, price, basis, rounding, sold, observed = (c.strip() for c in cells)", "record_id, kind, price, basis, rounding, sold, observed = cells", "spaces around a cell are not accepted"),
    ("X14", L, '    _need(kind in (SOLD_ALL, KIND_MULTIPLE), "kind")\n', '', "an unknown kind reads as multiple"),
    ("X15", L, "        _need(_date(sold), \"sold_date\")\n", "        _need(_DATE.fullmatch(sold) is not None, \"sold_date\")\n", "a sold date that is no calendar day (02-30)"),
    ("X16", C, "    return BUY_SIDE_SELL_FIRST + plain.today_text + plain.today_tail + held", "    return BUY_SIDE_SELL_FIRST + plain.today_text + held", "kind 3 loses the ratio in brackets under a sale"),
    ("X17", C, "_WITH_SALE_KINDS = (BUY_SIGNAL, BUY_TREND, BUY_REFERENCE, BUY_NO_FG_TABLE)", "_WITH_SALE_KINDS = (BUY_SIGNAL, BUY_TREND, BUY_REFERENCE)", "kind 4 has no request to report"),
    ("X18", C, "    if plain.buy_kind in (BUY_NONE, BUY_NO_FG_NONE):", "    if plain.buy_kind in (BUY_NONE,):", "kind 5 says 'if you sell, pass' though it has no signal"),
    ("X19", C, "body = _sell_top(sell) + [_buy_side(plain)] + list(plain.body[1:])", "body = _sell_top(sell) + [_buy_side(plain)] + list(plain.body)", "the buy sentence stays as a second bold line"),
    ("X20", C, '% (plain.label, SELL_HEAD[sell.state], plain.conclusion)', '% (plain.label, plain.conclusion, SELL_HEAD[sell.state])', "the heading has the buy conclusion first"),
    ("X21", C, "        heading, body = plain.heading, list(plain.body) + [_sell_line(sell)]\n    return heading, body + request,", "        heading, body = plain.heading, list(plain.body) + request + [_sell_line(sell)]\n        request = []\n    return heading, body + request,", "the request comes before the sale line"),
    ("X22", C, 'used = "判定に使った平均単価：%s（%s 報告）。売った後は「全部売却」と報告してください。" % (sell.price, sell.reported)', 'used = "判定に使った平均単価：%s（%s 報告）" % (sell.price, sell.reported)', "MET does not ask for the report of the sale"),
    ("X23", C, '_BASIS = {("fee_unknown", "unknown"): "手数料込み・丸め方は未確認のため幅を含めて判定",\n          ("fee_unknown", "half_up"): "手数料込みは未確認のため幅を含めて判定",\n          ("fee_included", "unknown"): "丸め方は未確認のため幅を含めて判定",',
     '_BASIS = {("fee_unknown", "unknown"): "手数料込み・丸め方は未確認のため幅を含めて判定",\n          ("fee_included", "unknown"): "手数料込みは未確認のため幅を含めて判定",\n          ("fee_unknown", "half_up"): "丸め方は未確認のため幅を含めて判定",', "the words of the width swapped"),
    ("X24", C, "    if sell is not None and type(sell) is not SellResult:\n        raise NotifyError(ARGS_INVALID, \"sell\")\n", "", "a wrong sell argument is not refused"),
    ("X25", C, '              "・市場状態は、保存した日までです。それより後の日は処理していません。", SELL_NOT_JUDGED]', '              SELL_NOT_JUDGED, "・市場状態は、保存した日までです。それより後の日は処理していません。"]', "the HALT line is not the last one"),
    ("X26", C, "        today = \"売る場合は、今夜の寄付きで全部です。\" + NO_LOSS + \"注文方法・指値は手元で決めます。\"", "        today = \"今夜の寄付きで全部売ります。\" + NO_LOSS + \"注文方法・指値は手元で決めます。\"", "MET says to sell without 'if you sell'"),
    ("X27", C, 'NO_LOSS = "平均単価を下回る値段では売りません（損切りはしません）。"', 'NO_LOSS = ""', "the no-loss sentence is gone"),
    ("X28", JOB, "        if report.plain.buy_kind is None:            # a day that could not be judged: no sale either\n            sell = not_judged()\n", "", "the job does not reset the sale of an unjudged day (compose still hides it)"),
    ("X29", JOB, "        return compose_notice(report, sessions, now, sell), sell.state\n    except Exception:\n        pass", "        return compose_notice(report, sessions, now, sell), sell.state\n    except (ValueError, TypeError):\n        pass", "only two kinds of error of the sale are caught"),
    ("X30", JOB, "    if report is not None and report.outcome == DONE and position is not None:", "    if report is not None and report.outcome == DONE and position is not None and position.state == 'HOLD':", "only a held position reaches the notice"),
    ("X31", JOB, "        if sell_state is not None:\n            sell_log.append(sell_state)", "        sell_log.append(sell_state or 'NONE')", "the record says NONE for a morning without a position object"),
    ("X32", E, 'commit = None if inputs is None else inputs.provenance.get("ledger_commit")', 'commit = None if inputs is None else inputs.provenance.get("market_commit")', "position.csv is read at the market commit"),
    ("X33", E, "        job = morning_job(s.store, s.outbox, s.sender, s.now, None, None, [], sell_log=sell_log)", "        job = morning_job(s.store, s.outbox, s.sender, s.now, None, None, [])", "an input error morning records no sale state"),
    ("X34", E, '        rec.add("position.record_id", position.record_id or "-")', '        rec.add("position.record_id", position.record_id or "-")\n        rec.add("position.reason", repr(getattr(position, "observed_at", None)))', "(control) one more record line"),
    ("X35", DSP, "            kind = BUY_TREND\n", "            kind = BUY_SIGNAL\n", "a trend day is carried as kind 1"),
    ("X36", DSP, '    return _Buy(BUY_REFERENCE, heading, today, "（目安は利用可能資金の%d%%）" % ratio, (reason,))', '    return _Buy(BUY_REFERENCE, heading, today + "（目安は利用可能資金の%d%%）" % ratio, "", (reason,))', "the ratio in brackets moves inside the bold"),
    ("X37", DSP, '        return _Buy(BUY_NO_FG_TABLE, "F&G未記録のため未確定", today, "", tuple(_branch_rows(result)) + (FG_NOT_RECORDED,))', '        return _Buy(BUY_NO_FG_NONE, "F&G未記録のため未確定", today, "", tuple(_branch_rows(result)) + (FG_NOT_RECORDED,))', "kind 4 is carried as kind 5"),
    ("X38", RV, "        if outcome != DONE and (soxl_close is not None or soxl_close_definition is not None):\n            raise ValueError(\"soxl_close\")\n", "", "a report that is not DONE may carry a close"),
    ("X39", J, "        b, low, high = _bounds(position.price, position.rounding)", "        b, low, high = _bounds(position.price, position.rounding)\n        b = b.normalize()", "(control) no change of behaviour expected: normalize b"),
    ("X40", J, "    unit = Decimal(1).scaleb(b.as_tuple().exponent)          # the unit of the last digit that was reported", "    unit = Decimal(1).scaleb(b.normalize().as_tuple().exponent)", "trailing zeros are not counted as reported digits (25.40 -> 0.1)"),
]

def run_one(tree, py, m):
    mid, name, old, new, what = m
    work = tempfile.mkdtemp(prefix="rmut_%s_" % mid, dir="/tmp/rev/mut")
    try:
        for item in os.listdir(tree):
            if item == ".git":
                continue
            src = os.path.join(tree, item)
            (shutil.copytree if os.path.isdir(src) else shutil.copy2)(src, os.path.join(work, item))
        path = os.path.join(work, name)
        text = open(path, encoding="utf-8").read()
        if text.count(old) != 1:
            return {"id": mid, "what": what, "status": "NOT_APPLIED(%d)" % text.count(old)}
        open(path, "w", encoding="utf-8").write(text.replace(old, new))
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        out = {"id": mid, "file": name, "what": what}
        for suite, pattern in (("v2_sell", "test_sell_0[1-5]*.py"), ("v2_notice", "test_*.py")):
            r = subprocess.run([py, "-B", "-W", "error::ResourceWarning", "-m", "unittest", "discover", "-s", "tests/" + suite, "-p", pattern],
                               cwd=work, env=env, capture_output=True, text=True)
            fails = [l for l in r.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:"))]
            out[suite] = {"exit": r.returncode, "failed": len(fails), "first": fails[:3],
                          "ran": next((l for l in r.stderr.splitlines() if l.startswith("Ran ")), None)}
        out["status"] = "DETECTED" if out["v2_sell"]["exit"] or out["v2_notice"]["exit"] else "NOT_DETECTED"
        return out
    finally:
        shutil.rmtree(work, True)

if __name__ == "__main__":
    tree, dest, workers, py = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
    with concurrent.futures.ThreadPoolExecutor(workers) as ex:
        results = list(ex.map(lambda m: run_one(tree, py, m), MUTANTS))
    json.dump(results, open(dest, "w"), ensure_ascii=False, indent=1)
    for r in results:
        by = "/".join(s for s in ("v2_sell", "v2_notice") if r.get(s, {}).get("exit"))
        print(r["id"], r["status"], by or "-", "|", r["what"])
