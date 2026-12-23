"""Reviewer's check 6: the whole text of the three named real-shaped days with a sale above (fictitious prices), its length
against the 1,900-character cut of the sender, and how the sender would cut it.
usage: show_texts.py <tested tree>"""
import os, sys
root = sys.argv[1]
sys.path.insert(0, os.path.join(root, "tests", "v2_sell")); sys.path.insert(0, root)
import sell_helpers as K
from v2_run.web import split_text, LIMIT
import datetime as dt
for name, (result, sessions) in K.REAL.items():
    for state in ("met", "boundary", "not_met"):
        report = K.report_of(result, notes=("%s の前に、F&Gの記録が無いセッションがありました: 2026-12-10、2026-12-11" % result.d,) if state == "met" else ())
        text = K.N.compose_notice(report, sessions, dt.datetime(2026, 12, 20, 7, 40, tzinfo=K.JST), K.SELLS[state]).text
        parts = split_text(text)
        print("==", name, state, "characters", len(text), "limit", LIMIT, "parts", len(parts), [len(p) for p in parts])
        if (name, state) in (("nov19", "met"), ("no_fg", "boundary"), ("dec14", "not_met")):
            print(text)
            if len(parts) > 1:
                print("-- second part starts with:", parts[1].split("\n")[1])
