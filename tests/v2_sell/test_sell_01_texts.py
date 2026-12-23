"""SELL-01: the words of the sell part (design 5 and acceptance 1). Every expected line is written here by hand from the
design; the prices are fictitious. The cells are the eight sell states by the six kinds of the buy side, plus a day that
could not be judged and the HALT / ERROR notices."""
import datetime as dt
import unittest

from sell_helpers import (A, N, R, REAL, RESULTS, SELLS, SESSIONS, above, below, display, sell, text_of, ROW_BOUNDARY,
                          ROW_MET, ROW_NOT_MET)

TODAY = "▶ **今日すること："
MET_TODAY = TODAY + ("売る場合は、今夜の寄付きで全部です。平均単価を下回る値段では売りません（損切りはしません）。注文方法・指値は"
                     "手元で決めます。**")
MET_LINES = [
    MET_TODAY,
    "手元で確かめること：画面の平均取得価額が 25.40 のままか（買い足した後に未報告なら、この判定は使えません）／未約定の注文",
    "理由：SOXL終値 30.71 ÷ 平均単価 25.40 ＝ 1.209 で、+20%以上（P20の利確条件）に届きました。",
    "判定に使った平均単価：25.40（12/14 07:12 報告）。売った後は「全部売却」と報告してください。"]
BOUNDARY_LINES = [
    TODAY + "取引履歴の受渡金額の合計で「保有株数 × 30.71 ÷ 受渡金額の合計 − 1」が 0.20 以上なら、売る場合は今夜の寄付きで全部です。"
    "平均単価を下回る値段では売りません（損切りはしません）。**",
    "手元で確かめること：画面の平均取得価額が 25.59 のままか／未約定の注文／途中で一部を売っていないか（一部を売ったことがあれば"
    "受渡金額の合計では計算できないので、今朝は見送り）",
    "理由：平均単価 25.59 は丸め・手数料の幅の中で、+20%ちょうど付近です（終値÷単価 1.200）。手元で確かめないなら今朝は見送り、"
    "明日の朝もう一度判定します。",
    "判定に使った平均単価：25.59（12/14 07:12 報告）"]
FIRST = "買いの側：売る場合は見送り、売らない場合は次のとおりです。"
BUY_SIDE = {       # design 5.6: the one line of the buy side under MET / BOUNDARY, per kind of the buy side
    "exfear_confirmed": FIRST + "今夜の寄付きで購入する場合、利用可能資金の100%が目安です（比率だけ。株数・金額は手元で）。",
    "trend_confirmed": FIRST + "今夜の寄付きで購入する場合、利用可能資金の25%が目安です。0株のとき、または全売却から3セッション"
                               "以上空けた再参加のときだけです（手元で確かめてください）。保有があるので、通常は該当しません。",
    "exfear_unconfirmed": FIRST + "合図の前提が確認できていません。購入するかは手元で判断してください。（目安は利用可能資金の100%）",
    "waiting_fg_trend": FIRST + "F&Gを見て、下の表で判断してください。F&Gは今夜の寄付きの前までに記録してください。",
    "no_fg_no_signal": "買いの側：購入の合図はありません。F&Gは今夜の寄付きの前までに記録してください。",
    "no_signal": "買いの側：このツールからの購入の合図はありません。",
}
ASKS = ("exfear_confirmed", "trend_confirmed", "exfear_unconfirmed", "waiting_fg_trend")     # (1) to (4)
ASK = "買ったら、次の朝までに新しい平均単価を報告してください。"
CONCLUSION = {
    "exfear_confirmed": "買い合図あり：利用可能資金の100%",
    "trend_confirmed": "買い合図あり：利用可能資金の25%（条件つき）",
    "exfear_unconfirmed": "買い合図の可能性あり（参考・未確認）：目安 利用可能資金の100%",
    "waiting_fg_trend": "F&G未記録のため未確定",
    "no_fg_no_signal": "買い合図なし（F&Gがどの値でも）",
    "no_signal": "買い合図なし",
}
END_LINES = {          # design 5.4: the one line of the other states
    "not_met": "売りのサイン：なし（平均単価 40.00・12/14 07:12報告で判定。目安は終値 48.00 以上）",
    "none": "売りのサイン：平均単価の報告が無いため判定していません",
    "flat": "売りのサイン：保有なし（12/29 全部売却の報告）",
    "multiple": "売りのサイン：保有が複数の口座区分に分かれているため判定していません",
    "unreadable": "売りのサイン：台帳が読めないため判定していません。チャットで知らせてください",
    "not_judged": "売りのサイン：今朝は判定していません",
}
DETAIL = {
    "met": "・売りのサイン（P20）：到達。報告 pos-20261214T0712、平均単価 25.40（手数料込み・丸め方は未確認のため幅を含めて判定）、"
           "終値÷単価 1.209",
    "boundary": "・売りのサイン（P20）：境界。報告 pos-20261214T0712、平均単価 25.59（手数料込み・丸め方は未確認のため幅を含めて判定）、"
                "終値÷単価 1.200",
    "not_met": "・売りのサイン（P20）：未達。報告 pos-20261214T0712、平均単価 40.00（手数料込み・丸め方は未確認のため幅を含めて判定）、"
               "終値÷単価 0.767",
    "none": "・売りのサイン（P20）：平均単価の報告がありません",
    "flat": "・売りのサイン（P20）：保有なし。報告 pos-20261230T0705、全部売却 12/29",
    "multiple": "・売りのサイン（P20）：判定していません（保有が複数の口座区分）。報告 pos-20261214T0700",
    "unreadable": "・売りのサイン（P20）：判定していません（台帳が読めません。理由コード: columns）",
    "not_judged": "・売りのサイン：今朝は判定していません",
}
NOT_JUDGED_DETAIL = "・売りのサイン：今朝は判定していません"


def label(name):
    return display.date_label(RESULTS[name].d)


class Table(unittest.TestCase):
    """Design 5.6: every cell, word for word."""

    def plain_parts(self, name):
        plain = display.plain_notice(RESULTS[name])
        return plain, list(plain.body)

    def test_the_states_are_the_eight_of_the_design(self):
        self.assertEqual(sorted(SELLS), sorted(["met", "boundary", "not_met", "none", "flat", "multiple", "unreadable",
                                                "not_judged"]))
        for name, result in SELLS.items():
            self.assertEqual(result.state.lower(), name)

    def test_met_and_boundary_put_the_sale_above_and_the_buy_side_in_one_line(self):
        for state, top in (("met", MET_LINES), ("boundary", BOUNDARY_LINES)):
            word = {"met": "P20の利確条件に到達（売りのサイン）", "boundary": "P20の利確条件の境界（手元で確認）"}[state]
            for name, side in BUY_SIDE.items():
                _plain, body = self.plain_parts(name)
                expected = (["【SOXL %sの判定】%s／%s" % (label(name), word, CONCLUSION[name])] + top + [side] + body[1:]
                            + ([ASK] if name in ASKS else []))
                self.assertEqual(above(text_of(RESULTS[name], SELLS[state])), expected, (state, name))

    def test_the_other_states_keep_the_notice_and_add_one_line(self):
        for state, line in END_LINES.items():
            for name in BUY_SIDE:
                plain, body = self.plain_parts(name)
                expected = [plain.heading] + body + [line] + ([ASK] if name in ASKS else [])
                self.assertEqual(above(text_of(RESULTS[name], SELLS[state])), expected, (state, name))

    def test_the_detail_ends_with_the_line_of_the_state(self):
        for state, line in DETAIL.items():
            for name in BUY_SIDE:
                plain, _body = self.plain_parts(name)
                self.assertEqual(below(text_of(RESULTS[name], SELLS[state])), list(plain.detail) + [line], (state, name))

    def test_every_kind_of_the_buy_side_is_in_the_table(self):
        kinds = {display.plain_notice(RESULTS[n]).buy_kind for n in BUY_SIDE}
        self.assertEqual(kinds, set(display.BUY_KINDS))

    def test_normal_confirmed_is_the_first_kind(self):
        self.assertIn(FIRST + "今夜の寄付きで購入する場合、利用可能資金の100%が目安です（比率だけ。株数・金額は手元で）。",
                      above(text_of(RESULTS["normal_confirmed"], SELLS["met"])))

    def test_a_day_that_could_not_be_judged_says_it_only_in_the_detail(self):
        for name in ("data_error", "conflict"):
            plain = display.plain_notice(RESULTS[name])
            self.assertIsNone(plain.buy_kind)
            for state in SELLS:
                text = text_of(RESULTS[name], SELLS[state], d=R.D)
                self.assertEqual(above(text), [plain.heading] + list(plain.body), (name, state))
                self.assertEqual(below(text), list(plain.detail) + [NOT_JUDGED_DETAIL], (name, state))

    def test_the_halt_and_the_error_always_say_it(self):
        halt = N.compose_notice(A.RunReport(A.STALE, R.D, (), None, "x", code="run_session_unconfirmed"), SESSIONS,
                                dt.datetime(2026, 1, 10, 7, 40, tzinfo=dt.timezone.utc)).text
        error = N.compose_error_notice(R.D, "unexpected_error", "ValueError").text
        for text in (halt, error):
            self.assertEqual(below(text)[-1], NOT_JUDGED_DETAIL)
            self.assertNotIn("売りのサイン", "\n".join(above(text)))

    def test_the_gap_lines_and_the_after_open_note_come_after_the_sale_line(self):
        from sell_helpers import report_of
        report = report_of(RESULTS["no_signal"], notes=("【今回の追いつきで見つかった欠測】",))
        lines = N.compose_notice(report, SESSIONS, dt.datetime(2026, 1, 10, 7, 40, tzinfo=dt.timezone.utc),
                                 SELLS["not_met"]).text.split("\n")
        body = lines[:lines.index(display.SEPARATOR)]
        self.assertEqual(body[-2:], [END_LINES["not_met"], "【今回の追いつきで見つかった欠測】"])

    def test_a_wrong_sell_argument_is_refused(self):
        from sell_helpers import report_of
        with self.assertRaises(N.NotifyError):
            N.compose_notice(report_of(RESULTS["no_signal"]), SESSIONS,
                             dt.datetime(2026, 1, 10, 7, 40, tzinfo=dt.timezone.utc), "MET")


class Examples(unittest.TestCase):
    """The examples of design 5.1 to 5.3 on the days of the request (the extreme-fear day that was already used, and the
    signal morning)."""

    def test_5_1_met_without_a_signal(self):
        result, sessions = REAL["dec14"]
        lines = above(text_of(result, sell(ROW_MET), sessions))
        plain = display.plain_notice(result)
        self.assertEqual(lines, [
            "【SOXL 12/14(月)の判定】P20の利確条件に到達（売りのサイン）／買い合図なし"] + MET_LINES + [
            "買いの側：このツールからの購入の合図はありません。"] + list(plain.body[1:]))
        self.assertTrue(lines[6].startswith("理由：F&G 24"))

    def test_5_2_met_with_a_signal(self):
        result, sessions = REAL["nov19"]
        row = "pos-20261119T0712,avg_cost,37.00,fee_unknown,unknown,,2026-11-19T07:12+09:00"
        lines = above(text_of(result, sell(row, close=45.29999923706055), sessions))
        self.assertEqual(lines[0], "【SOXL 11/19(木)の判定】P20の利確条件に到達（売りのサイン）／買い合図あり：利用可能資金の100%")
        self.assertEqual(lines[5:], [
            BUY_SIDE["exfear_confirmed"],
            "手元で確かめること：保有株数／利用可能USD／未約定の注文",
            "理由：F&G 18 で極端恐怖の帯（25未満）に入り、極端恐怖の合図が出せる状態でした。",
            ASK])

    def test_5_3_boundary(self):
        result, sessions = REAL["dec14"]
        lines = above(text_of(result, sell(ROW_BOUNDARY), sessions))
        self.assertEqual(lines[:6], ["【SOXL 12/14(月)の判定】P20の利確条件の境界（手元で確認）／買い合図なし"]
                         + BOUNDARY_LINES + ["買いの側：このツールからの購入の合図はありません。"])

    def test_the_old_notice_has_only_the_fixed_changes_of_the_detail(self):
        text = text_of(RESULTS["no_signal"])
        self.assertIn("・P20の原価目安 b*=40.00（SOXL終値 48.00÷1.2、終値は表示だけ丸めています）。本人の判定は上の『売りのサイン』の行です",
                      text.split("\n"))
        self.assertNotIn("b*と原価の差が0.01未満", text)
        self.assertEqual(below(text)[-1], "・株数・金額・注文方式・指値は出しません")
        self.assertNotIn("売りのサイン：", text)
        self.assertNotIn(ASK, text)


if __name__ == "__main__":
    unittest.main()
