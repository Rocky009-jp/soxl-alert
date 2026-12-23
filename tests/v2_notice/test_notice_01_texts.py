"""NOTICE-01 .. NOTICE-07: the plain notice (N-01 .. N-05 and N-07 of the request).

Expected texts are literals written here (taken from section 3 of the request); the numbers are compared with rule.ratio of the
judgment; what must not change (N-02) is compared with golden_090dfce.json, which notice_cases.facts made once at the code
start 090dfce. The real days are rebuilt with rows of the same shape (the real series is not read). Nothing here opens a
socket, reads the clock or writes outside a temporary directory."""
import dataclasses
import json
import os
import re
import sys
import unittest
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
for _p in (HERE, ROOT, os.path.join(ROOT, "tests", "v2_core"), os.path.join(ROOT, "tests", "v2_notify"),
           os.path.join(ROOT, "tests", "v2_ratio")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import notice_cases as C  # noqa: E402
import ratio_cases as R  # noqa: E402
import s4b_helpers as H  # noqa: E402  (existing helper; it also disables sockets)
import v2_helpers as h  # noqa: E402  (existing helper of the core tests)
import v2_daily_run as A  # noqa: E402
import v2_notify as N  # noqa: E402
from v2_core import display  # noqa: E402
from v2_core.engine import RuleResult, RuleStatus, RunClass  # noqa: E402
from v2_core.state import MarketState  # noqa: E402
from v2_core.tri import Tri  # noqa: E402
from v2_run.web import LIMIT, PREVIEW_HEAD, live_text, split_text  # noqa: E402

JST = timezone(timedelta(hours=9))
NOW = datetime(2026, 1, 10, 7, 40, tzinfo=JST)
SESSIONS = h.make_sessions(R.DATES)
RESULTS = dict(R.results(ROOT))
RESULTS.update(C.more_results(ROOT))
REAL = C.real_cases(ROOT)
with open(os.path.join(HERE, "golden_090dfce.json"), encoding="utf-8") as _f:
    GOLDEN = json.load(_f)
with open(os.path.join(HERE, "expected_texts.json"), encoding="utf-8") as _f:
    EXPECTED_TEXTS = json.load(_f)

SEP = "────────"
TODAY = "▶ **今日すること："
NOT_DECIDED = "今朝は判定できませんでした（条件未達ではありません）"
HALT_TODAY = ("▶ **今日すること：この通知を買い合図として扱わないでください。8:40の2回目で判定が届くことがあります。"
              "届かなければチャットで知らせてください。**")
INTERNAL = ("armed", "normal_raw", "decision", "streak", "確認済みtrue", "確認済みfalse", "Tri", "UNKNOWN", "NO_SIGNAL",
            "PENDING", "CONDITION_MET", "REFERENCE_UNCONFIRMED", "WAITING_FG", "RunClass", "observation", "record_id")
FORBIDDEN_ASSERTIONS = ["購入条件確定", "購入条件は確定しました", "売却を推奨", "売却してください", "買ってください", "成行",
                        "S+3に購入", "あなたのP20が成立", "初回です", "再参加です"]
SIGNAL_NAMES = ("exfear_confirmed", "normal_confirmed", "trend_confirmed")
REFERENCE_NAMES = ("exfear_unconfirmed", "normal_unconfirmed")
NO_FG_NAMES = ("waiting_fg_weak", "waiting_fg_trend", "waiting_fg_normal", "no_fg_normal_after_normal",
               "no_fg_normal_not_ready", "no_fg_unconfirmed", "no_fg_no_signal")
FIRST_DAY = "2026-01-09"           # D of the scenarios: a Friday


def report_of(result, d=None, notes=()):
    plain = display.plain_notice(result)._replace(notes=tuple(notes))
    return A.RunReport(A.DONE, d or result.d, (), "PREPARED", display.render_message(result), plain=plain)


def notice_of(result, sessions=SESSIONS, d=None):
    return N.compose_notice(report_of(result, d), sessions, NOW).text


def above(text):
    """The lines above the separator (what a person reads first)."""
    return text.split("\n" + SEP + "\n")[0].split("\n")


def below(text):
    return text.split("\n" + SEP + "\n")[1].split("\n")


class Weekday(unittest.TestCase):
    def test_the_heading_date_is_the_us_session_date_with_its_weekday(self):
        # written by the calendar of the request: 2026-12-14 is a Monday, 2026-11-19 a Thursday, 2026-01-09 a Friday
        for d, label in (("2026-12-14", "12/14(月)"), ("2026-12-15", "12/15(火)"), ("2026-12-16", "12/16(水)"),
                         ("2026-11-19", "11/19(木)"), ("2026-01-09", "1/9(金)"), ("2026-01-10", "1/10(土)"),
                         ("2026-01-11", "1/11(日)")):
            self.assertEqual(display.date_label(d), label, d)

    def test_not_a_date_gives_none(self):
        for bad in (None, "", "2026-1-9", "20261214", "2026-13-01", "2026-02-30", "２０２６-12-14", 5, "2026/12/14"):
            self.assertIsNone(display.date_label(bad), bad)


class NoSignal(unittest.TestCase):
    """N-01: a day without a signal, each band with its reason."""

    def lines(self, name):
        return above(notice_of(RESULTS[name]))

    def test_extreme_fear_band_with_the_signal_already_used(self):
        lines = self.lines("no_signal_exfear_consumed")
        self.assertEqual(lines, [
            "【SOXL 1/9(金)の判定】買い合図なし",
            TODAY + "このツールからの購入の合図はありません。**",
            "理由：F&G 20 は極端恐怖の帯（25未満）ですが、前にF&Gが25未満になってから、F&Gが30以上の日がまだ3日続いていない"
            "ため、極端恐怖の合図は出ません。",
            "極端恐怖・通常買いの合図は、F&Gが30以上の日が3日続くとまた出せる状態に戻ります（今は0日／3日）。"])

    def test_the_decimal_value_is_shown_as_it_is(self):
        self.assertIn("理由：F&G 24.5 は極端恐怖の帯", self.lines("ready_decimal_fg")[2])

    def test_normal_band_reasons(self):
        self.assertEqual(self.lines("normal_market_not_met")[2],
                         "理由：F&G 27 は通常買いの帯（25〜29）ですが、市場側の条件（SOXX・RSIなど）が揃っていません。")
        self.assertEqual(self.lines("normal_after_normal")[2],
                         "理由：通常買いの条件は前のセッションから続いており、合図は条件が揃った最初の日だけです。")
        self.assertEqual(self.lines("normal_not_ready")[2],
                         "理由：市場側の条件は揃っていますが、F&Gが30以上の日がまだ3日続いていないため、通常買いの合図は出ません。")

    def test_trend_band_reason(self):
        self.assertEqual(self.lines("trend_not_met")[2],
                         "理由：F&G 33 は30以上ですが、トレンド参加の条件（SOXXが200日平均より上で、RSIが55を上抜けた日）に当たりません。")
        self.assertEqual(self.lines("no_signal")[2].split("ですが、")[0], "理由：F&G 40 は30以上")

    def test_the_line_on_the_next_signals_follows_the_state_after_the_day(self):
        ready = "極端恐怖・通常買いの合図は出せる状態です。"
        unknown = "記録の途切れのため、合図が出せる状態かは不明です。"
        back = "極端恐怖・通常買いの合図は、F&Gが30以上の日が3日続くとまた出せる状態に戻ります（今は%d日／3日）。"
        self.assertEqual(self.lines("no_signal")[3], ready)                       # armed and confirmed
        self.assertEqual(self.lines("ready_after_third_day")[3], ready)           # the third day of 30 or more makes it ready
        self.assertEqual(self.lines("ready_unknown")[3], unknown)
        self.assertEqual(self.lines("ready_one_day")[3], back % 1)                # the count is the one after the day
        self.assertEqual(self.lines("no_signal_exfear_consumed")[3], back % 0)
        self.assertEqual(self.lines("normal_not_ready")[3], back % 0)

    def test_the_count_comes_from_the_state_after_the_day_not_a_written_number(self):
        result = RESULTS["ready_one_day"]
        changed = dataclasses.replace(result, next_state=dataclasses.replace(result.next_state, streak=2))
        self.assertIn("（今は2日／3日）", above(notice_of(changed))[3])

    def test_a_day_without_a_signal_names_no_ratio_and_no_shares(self):
        for name in ("no_signal", "no_signal_exfear_consumed", "normal_market_not_met", "trend_not_met", "ready_one_day"):
            top = "\n".join(above(notice_of(RESULTS[name])))
            self.assertNotIn("利用可能資金の", top, name)
            self.assertNotIn("買い合図あり", top, name)


class SignalDays(unittest.TestCase):
    """N-01: a day with a signal (confirmed, and reference / unconfirmed)."""

    def lines(self, name):
        return above(notice_of(RESULTS[name]))

    def test_extreme_fear(self):
        self.assertEqual(self.lines("exfear_confirmed"), [
            "【SOXL 1/9(金)の判定】買い合図あり：利用可能資金の100%",
            TODAY + "今夜の寄付きで購入する場合、利用可能資金の100%が目安です（比率だけ。株数・金額は手元で）。**",
            "手元で確かめること：保有株数／利用可能USD／未約定の注文",
            "理由：F&G 20 で極端恐怖の帯（25未満）に入り、極端恐怖の合図が出せる状態でした。"])

    def test_normal_buy(self):
        self.assertEqual(self.lines("normal_confirmed"), [
            "【SOXL 1/9(金)の判定】買い合図あり：利用可能資金の100%",
            TODAY + "今夜の寄付きで購入する場合、利用可能資金の100%が目安です（比率だけ。株数・金額は手元で）。**",
            "手元で確かめること：保有株数／利用可能USD／未約定の注文",
            "理由：F&G 27 が通常買いの帯（25〜29）に入り、市場側の条件が揃った最初の日で、合図が出せる状態でした。"])

    def test_trend_entry_is_conditional(self):
        self.assertEqual(self.lines("trend_confirmed"), [
            "【SOXL 1/9(金)の判定】買い合図あり：利用可能資金の25%（条件つき）",
            TODAY + "今夜の寄付きで購入する場合、利用可能資金の25%が目安です。0株のとき、または全売却から3セッション以上空けた"
            "再参加のときだけです（手元で確かめてください）。**",
            "手元で確かめること：保有株数／全売却歴／利用可能USD／未約定の注文",
            "理由：F&G 33 は30以上で、SOXXが200日平均より上、RSIが55を上抜けました。"])

    def test_reference_unconfirmed_is_not_said_like_a_signal(self):
        self.assertEqual(self.lines("exfear_unconfirmed"), [
            "【SOXL 1/9(金)の判定】買い合図の可能性あり（参考・未確認）：目安 利用可能資金の100%",
            TODAY + "合図の前提が確認できていません。購入するかは手元で判断してください。**（目安は利用可能資金の100%）",
            "理由：F&G 20 は極端恐怖の帯ですが、記録の途切れのため、合図が出せる状態だったかを確認できません。"])
        self.assertEqual(self.lines("normal_unconfirmed")[2],
                         "理由：F&G 27 は通常買いの帯で、市場側の条件は揃っていますが、記録の途切れのため、"
                         "合図が出せる状態だったかを確認できません。")

    def test_the_ratio_is_the_one_of_the_rule_and_never_a_written_in_number(self):
        for name in SIGNAL_NAMES + REFERENCE_NAMES:
            rule = next(r for r in RESULTS[name].rules.values() if r.status in (RuleStatus.MET, RuleStatus.UNCONFIRMED))
            top = "\n".join(self.lines(name))
            self.assertEqual(sorted(set(re.findall(r"利用可能資金の(\d+)%", top))), [str(rule.ratio)], name)
        for name, rule_name in (("trend_confirmed", "TREND"), ("exfear_confirmed", "EXFEAR"), ("exfear_unconfirmed", "EXFEAR")):
            result = RESULTS[name]
            rules = dict(result.rules)
            rules[rule_name] = dataclasses.replace(rules[rule_name], ratio=40)
            top = "\n".join(above(notice_of(dataclasses.replace(result, rules=rules))))
            self.assertEqual(sorted(set(re.findall(r"利用可能資金の(\d+)%", top))), ["40"], name)

    def test_the_rule_of_the_signal_is_the_first_of_its_kind(self):
        result = RESULTS["exfear_confirmed"]
        rules = dict(result.rules)
        rules["TREND"] = RuleResult("TREND", RuleStatus.MET, 25, ["fg_at_least_30"])
        both = dataclasses.replace(result, rules=rules)
        self.assertEqual(above(notice_of(both))[0], "【SOXL 1/9(金)の判定】買い合図あり：利用可能資金の100%")
        rules = dict(result.rules)
        rules["EXFEAR"] = dataclasses.replace(rules["EXFEAR"], status=RuleStatus.UNCONFIRMED)
        reference = dataclasses.replace(result, rules=rules, run_class=RunClass.REFERENCE_UNCONFIRMED)
        self.assertIn("買い合図の可能性あり（参考・未確認）", above(notice_of(reference))[0])

    def test_a_confirmed_signal_is_the_only_one_that_says_a_signal_and_bolds_a_ratio(self):
        for name in SIGNAL_NAMES:
            lines = self.lines(name)
            self.assertIn("買い合図あり", lines[0], name)
            self.assertRegex(lines[1], r"利用可能資金の\d+%が目安です", name)
        for name in REFERENCE_NAMES + NO_FG_NAMES + ("no_signal", "no_signal_exfear_consumed"):
            top = "\n".join(self.lines(name))
            self.assertNotIn("買い合図あり", top, name)
            self.assertNotRegex(top, r"\*\*[^*\n]*利用可能資金の\d+%[^*\n]*\*\*", name)      # no bold ratio


class TodayLine(unittest.TestCase):
    """Rocky's ask: 今日すること, right under the heading, in bold, in every kind of morning."""

    def test_it_is_the_second_line_and_bold_in_every_scenario(self):
        for name, result in RESULTS.items():
            lines = above(notice_of(result))
            self.assertEqual(len(lines[0].splitlines()), 1, name)
            self.assertTrue(lines[0].startswith("【SOXL"), name)
            self.assertTrue(lines[1].startswith(TODAY), name)
            self.assertEqual(lines[1].count("**"), 2, name)
            self.assertEqual(lines.count(lines[1]), 1, name)
            self.assertEqual(sum(1 for t in lines if "今日すること" in t), 1, name)

    def test_the_halt_and_the_error_have_it_in_the_same_place(self):
        for text in (N.compose_error_notice(R.D, "run_args_invalid", "RunError").text,
                     N.compose_notice(A.RunReport(A.STALE, R.D, (), None, "x", code="run_session_unconfirmed"), SESSIONS,
                                      NOW).text):
            self.assertEqual(text.splitlines()[1], HALT_TODAY)


class NoFg(unittest.TestCase):
    """N-01: a morning without the F&G."""

    def lines(self, name):
        return above(notice_of(RESULTS[name]))

    def test_the_table_of_a_day_where_the_trend_can_hold(self):
        self.assertEqual(self.lines("waiting_fg_trend"), [
            "【SOXL 1/9(金)の判定】F&G未記録のため未確定",
            TODAY + "F&Gを見て、下の表で判断してください。F&Gは今夜の寄付きの前までに記録してください。**",
            "・25未満 → 買い合図が出ます：利用可能資金の100%",
            "・25〜29 → 買い合図なし（市場側の条件が揃っていません）",
            "・30以上 → 買い合図が出ます：利用可能資金の25%（条件つき。0株か再参加かは手元で）",
            "再通知はありません。記録しないと、次の朝の判定で合図の準備が「不明」になります。"])

    def test_the_rows_follow_the_rules(self):
        self.assertEqual(self.lines("waiting_fg_weak")[2:5], [
            "・25未満 → 買い合図が出ます：利用可能資金の100%",
            "・25〜29 → 買い合図なし（市場側の条件が揃っていません）",
            "・30以上 → 買い合図なし（トレンド参加の条件に当たりません）"])
        self.assertEqual(self.lines("waiting_fg_normal")[3], "・25〜29 → 買い合図が出ます：利用可能資金の100%")
        self.assertEqual(self.lines("no_fg_normal_after_normal")[3],
                         "・25〜29 → 買い合図なし（条件が前のセッションから続いており、最初の日ではありません）")
        self.assertEqual(self.lines("no_fg_unconfirmed")[2:4], [
            "・25未満 → 買い合図が出ます：利用可能資金の100%（参考・未確認）",
            "・25〜29 → 買い合図が出ます：利用可能資金の100%（参考・未確認）"])

    def test_every_number_of_a_row_is_the_ratio_of_its_rule(self):
        for name in ("waiting_fg_trend", "waiting_fg_normal", "no_fg_unconfirmed"):
            result = RESULTS[name]
            rows = [t for t in self.lines(name) if t.startswith("・")]
            pending = [r for r in result.rules.values() if r.status is RuleStatus.PENDING_FG]
            self.assertEqual([int(re.search(r"利用可能資金の(\d+)%", t).group(1)) for t in rows
                              if "利用可能資金の" in t], [r.ratio for r in pending], name)
        result = RESULTS["waiting_fg_trend"]
        rules = dict(result.rules)
        rules["TREND"] = dataclasses.replace(rules["TREND"], ratio=40)
        self.assertIn("利用可能資金の40%（条件つき", notice_of(dataclasses.replace(result, rules=rules)))

    def test_no_row_and_no_line_says_that_a_signal_is_there(self):
        for name in NO_FG_NAMES:
            text = notice_of(RESULTS[name])
            self.assertNotIn("買い合図あり", text, name)
            self.assertNotIn("**利用可能資金", text, name)

    def test_a_day_that_has_no_signal_whatever_the_f_and_g_is(self):
        self.assertEqual(self.lines("no_fg_no_signal"), [
            "【SOXL 1/9(金)の判定】買い合図なし（F&Gがどの値でも）",
            TODAY + "購入の合図はありません。F&Gは今夜の寄付きの前までに記録してください。**",
            "理由：今日は、F&Gがどの値でも買いの条件が揃いません。",
            "再通知はありません。記録しないと、次の朝の判定で合図の準備が「不明」になります。"])
        self.assertEqual(self.lines("no_fg_normal_not_ready")[0], "【SOXL 1/9(金)の判定】買い合図なし（F&Gがどの値でも）")


class NotJudged(unittest.TestCase):
    """N-01: a morning that gave no judgment (the core's error, a halt, the error notice)."""

    def test_data_error_and_conflict_of_the_core(self):
        for name, today in (("data_error", HALT_TODAY),
                            ("conflict", "▶ **今日すること：F&Gの記録が重なっています。チャットで知らせてください。**")):
            result = RESULTS[name]
            lines = above(notice_of(result, d=result.d))
            self.assertEqual(lines[0], "【SOXL %s】%s" % (display.date_label(result.d), NOT_DECIDED), name)
            self.assertEqual(lines[1], today, name)
            self.assertTrue(lines[2].startswith("理由："), name)
            self.assertTrue(lines[2].endswith("前日の値や古い日付で補っていません。"), name)
        self.assertEqual(above(notice_of(RESULTS["data_error"]))[2],
                         "理由：対象の日が取引日の一覧にありません。前日の値や古い日付で補っていません。")
        self.assertEqual(above(notice_of(RESULTS["conflict"]))[2],
                         "理由：同じ日のF&Gの記録が重なり、内容が食い違っています。前日の値や古い日付で補っていません。")

    def test_the_hint_of_a_conflict_stays_in_the_detail(self):
        text = notice_of(RESULTS["conflict"])
        self.assertIn("・decisionは1日1件だけです。", below(text)[3] + "\n".join(below(text)))
        self.assertNotIn("decision", "\n".join(above(text)))

    def test_a_halt_is_made_from_the_code_and_names_the_plain_reason(self):
        for outcome in (A.STALE, A.STOPPED):
            report = A.RunReport(outcome, R.D, (), None, "x", code="run_session_unconfirmed", field="sessions",
                                 detail="2026-01-12")
            lines = N.compose_notice(report, SESSIONS, NOW).text.split("\n")
            self.assertEqual(lines[:3], ["【SOXL 1/9(金)】" + NOT_DECIDED, HALT_TODAY,
                                          "理由：対象のセッションの価格がまだ確定していません。前日の値や古い日付で補っていません。"])
            self.assertEqual(lines[3], SEP)
            self.assertEqual(lines[4:], ["詳細（記録用） 対象D=2026-01-09", "・理由コード: run_session_unconfirmed（sessions）",
                                         "・対象のセッション: 2026-01-12", "・この実行で保存した日: なし",
                                         "・今朝は結果を出していません。条件未達ではありません。前日の値や古い日付で補ってもいません。",
                                         "・市場状態は、保存した日までです。それより後の日は処理していません。",
                                          "・売りのサイン：今朝は判定していません"])

    def test_an_unknown_code_is_shown_as_the_code(self):
        report = A.RunReport(A.STOPPED, R.D, (), None, "x", code="some_new_code")
        self.assertEqual(N.compose_notice(report, SESSIONS, NOW).text.split("\n")[2],
                         "理由コード：some_new_code。前日の値や古い日付で補っていません。")

    def test_the_error_notice_with_and_without_a_target_day(self):
        with_target = N.compose_error_notice("2026-01-09", "unexpected_error", "ZeroDivisionError").text.split("\n")
        self.assertEqual(with_target[0], "【SOXL 1/9(金)】" + NOT_DECIDED)
        self.assertEqual(with_target[2], "理由：想定外のエラーが起きました。前日の値や古い日付で補っていません。")
        self.assertEqual(with_target[4:], ["詳細（記録用） 対象D=2026-01-09", "・理由コード: unexpected_error",
                                           "・例外の型: ZeroDivisionError", "・今朝は結果を出していません。条件未達ではありません。",
                                           "・売りのサイン：今朝は判定していません"])
        without = N.compose_error_notice("2026-01-10", "run_no_closed_session", None, d_is_target=False).text.split("\n")
        self.assertEqual(without[0], "【SOXL】" + NOT_DECIDED)             # no target day: no date in the heading
        self.assertEqual(without[4], "詳細（記録用） 日付（UTC）=2026-01-10")
        self.assertNotIn("例外の型", "\n".join(without))

    def test_the_plain_words_of_the_codes_have_no_internal_word(self):
        for code, words in display.CODE_PLAIN.items():
            self.assertTrue(words and "_" not in words, code)
            for word in INTERNAL:
                self.assertNotIn(word, words, code)


class Forbidden(unittest.TestCase):
    """N-03: nothing a person must not read, in every scenario."""

    def texts(self):
        out = {name: notice_of(result) for name, result in RESULTS.items()}
        for name, (result, sessions) in REAL.items():
            out["real:" + name] = notice_of(result, sessions)
        return out

    def test_no_share_count_amount_order_or_assertion_of_the_person_s_own_status(self):
        for name, text in self.texts().items():
            self.assertNotRegex(text, r"(?<![\d,])(?:[2-9]|[1-9][\d,]*\d)[\d,]*\s*株", name)
            self.assertNotRegex(text, r"[¥$]\s*\d|\d\s*(円|USD)", name)
            for phrase in FORBIDDEN_ASSERTIONS:
                self.assertNotIn(phrase, text, (name, phrase))
            if name not in ("data_error", "conflict"):                    # a day that was not judged says no such thing
                self.assertIn("株数・金額・注文方式・指値は出しません", text, name)

    def test_no_internal_word_above_the_separator(self):
        for name, text in self.texts().items():
            top = "\n".join(above(text))
            for word in INTERNAL:
                self.assertNotIn(word, top, (name, word))
            self.assertNotRegex(top, r"[a-z]+_[a-z_]+", name)               # no code word (an unknown code is the exception)

    def test_a_person_s_own_status_is_never_asserted(self):
        for name in SIGNAL_NAMES:
            top = "\n".join(above(notice_of(RESULTS[name])))
            self.assertNotIn("保有しています", top)
            self.assertNotIn("0株です", top)
        self.assertIn("手元で確かめてください", above(notice_of(RESULTS["trend_confirmed"]))[1])

    def test_no_secret_path_or_url(self):
        for name, text in self.texts().items():
            for word in ("http", "://", "webhook", "hooks", "/home", "/tmp", "token", "Traceback"):
                self.assertNotIn(word, text, (name, word))


class OneLineAndSplit(unittest.TestCase):
    """N-04: the heading is one line; the heading, the line of today and the reason are in the first message."""

    def test_the_heading_is_one_short_line(self):
        for name, result in RESULTS.items():
            heading = notice_of(result).split("\n", 1)[0]
            self.assertLess(len(heading), 80, name)
            self.assertEqual(len(heading.splitlines()), 1, name)
        report = A.RunReport(A.STALE, R.D, (), None, "x", code="run_session_unconfirmed")
        self.assertLess(len(N.compose_notice(report, SESSIONS, NOW).text.split("\n", 1)[0]), 80)

    def test_an_ordinary_morning_is_one_message(self):
        for name in ("no_signal", "no_signal_exfear_consumed", "exfear_confirmed", "normal_confirmed", "trend_confirmed",
                     "exfear_unconfirmed", "waiting_fg_trend", "waiting_fg_weak", "data_error", "conflict"):
            text = notice_of(RESULTS[name])
            self.assertLess(len(text), LIMIT, name)
            self.assertEqual(len(split_text(live_text(text))), 1, name)
        for name, (result, sessions) in REAL.items():
            self.assertLess(len(notice_of(result, sessions)), LIMIT, name)

    def test_the_top_three_parts_stay_in_the_first_message_when_the_notice_is_long(self):
        for name in ("exfear_confirmed", "trend_confirmed", "waiting_fg_trend", "no_signal_exfear_consumed",
                     "exfear_unconfirmed", "conflict"):
            text = notice_of(RESULTS[name])
            long_text = text + "\n" + "\n".join("・行%03d " % i + "あ" * 60 for i in range(40))
            parts = split_text(live_text(long_text))
            self.assertGreater(len(parts), 1, name)
            first = parts[0].split("\n")
            self.assertEqual(first[0], "（1/%d）" % len(parts), name)
            top = above(text)
            self.assertEqual(first[1:1 + len(top)], top, name)             # the heading, today, the reason and the rest above
            self.assertIn(SEP, first, name)
            for part in parts:
                self.assertLessEqual(len(part), LIMIT + 12)


class Notes(unittest.TestCase):
    """The notes of some mornings stay above the separator, after the reason."""

    def test_gap_lines_come_from_the_report_and_stay_above_the_separator(self):
        result = RESULTS["no_signal"]
        notes = ("【今回の追いつきで見つかった欠測】", "・2026-01-08 を処理しました。直前までのF&Gの記録が途切れていました（記録の無いセッション: 2026-01-07）。")
        lines = N.compose_notice(report_of(result, notes=notes), SESSIONS, NOW).text.split("\n")
        at = lines.index(notes[0])
        self.assertEqual(lines[at:at + 2], list(notes))
        self.assertLess(at, lines.index(SEP))
        self.assertEqual(lines[at - 1][:3], "極端恐")                          # right after the body

    def test_the_gap_lines_of_a_run_have_no_internal_word(self):
        from v2_daily_run.run import _plain_gap_lines
        days = [A.ConsumedDay("2026-01-08", "PREPARED", True, ("2026-01-07",)), A.ConsumedDay("2026-01-09", "PREPARED", False, ())]
        lines = _plain_gap_lines(days)
        self.assertEqual(lines[0], "【今回の追いつきで見つかった欠測】")
        self.assertEqual(len(lines), 2)
        for word in INTERNAL:
            self.assertNotIn(word, "\n".join(lines), word)
        self.assertEqual(_plain_gap_lines([days[1]]), ())


class Detail(unittest.TestCase):
    """The detail below the separator: in this order, short, with no heading of the local preview."""

    def test_the_detail_of_a_day_without_a_signal(self):
        text = notice_of(RESULTS["no_signal"])
        self.assertEqual(below(text)[0], "詳細（記録用） 対象D=2026-01-09（米国セッション）")
        self.assertEqual(below(text)[1], "・F&G 40（1/10 10:00 記録）".replace("10:00", "10:00"))
        self.assertTrue(below(text)[2].startswith("・極端恐怖：不成立（"))
        self.assertTrue(below(text)[3].startswith("・合図の準備（Dの判定に使った値）：できている（確認済み）、F&G 30以上の連続："))
        self.assertTrue(below(text)[4].startswith("・P20の原価目安 b*=40.00（SOXL終値 48.00÷1.2"))
        self.assertEqual(below(text)[-1], "・株数・金額・注文方式・指値は出しません")

    def test_the_time_of_the_record_is_in_japan_time(self):
        # 2026-12-14T21:29:00+00:00 is 06:29 of the 15th in Japan; 2026-11-19T21:26:00+00:00 is 06:26 of the 20th
        self.assertIn("・F&G 24（12/15 06:29 記録）", notice_of(*REAL["dec14"]))
        self.assertIn("・F&G 18（11/20 06:26 記録）", notice_of(*REAL["nov19"]))

    def test_b_star_is_the_floor_of_the_raw_close_and_only_the_shown_close_is_rounded(self):
        # 30.709999084472656 / 1.2 = 25.5916...: 25.59; 45.29999923706055 / 1.2 = 37.7499...: 37.74 (while 45.30 / 1.2 = 37.75)
        self.assertIn("b*=25.59（SOXL終値 30.71÷1.2、終値は表示だけ丸めています）", notice_of(*REAL["dec14"]))
        self.assertIn("b*=37.74（SOXL終値 45.30÷1.2、終値は表示だけ丸めています）", notice_of(*REAL["nov19"]))
        self.assertNotIn("b*と原価の差が0.01未満の境界付近は、", notice_of(*REAL["dec14"]))

    def test_without_the_close_there_is_no_b_star(self):
        text = notice_of(RESULTS["no_close"])
        self.assertIn("・P20の原価目安 b*：SOXL D終値が入力にないため表示しません", text)
        self.assertNotIn("b*と原価", text)

    def test_the_profile_lines_of_a_signal_day_and_of_a_morning_without_the_f_and_g_stay_in_the_detail(self):
        for name in SIGNAL_NAMES + REFERENCE_NAMES + ("waiting_fg_trend",):
            bottom = "\n".join(below(notice_of(RESULTS[name])))
            self.assertIn("手元確認: 保有株数／全売却歴／利用可能USD／未約定注文", bottom, name)
            self.assertIn("P20保有があり本人にP20が成立し得る場合は、売却側の手元確認が先です", bottom, name)
        self.assertIn("再参加はD−S≧3", "\n".join(below(notice_of(RESULTS["trend_confirmed"]))))
        self.assertNotIn("条件が成立した場合の口座条件は、手元で確認してください", notice_of(RESULTS["no_signal"]))

    def test_the_detail_names_the_rules_in_plain_words(self):
        text = "\n".join(below(notice_of(RESULTS["no_signal_exfear_consumed"])))
        self.assertIn("極端恐怖：不成立（F&Gは25未満、合図の準備は消費済み）", text)
        self.assertIn("通常買い：不成立（F&Gは25〜29の帯の外）", text)
        self.assertIn("トレンド参加：不成立（F&Gは30未満）", text)
        self.assertIn("・合図の準備（Dの判定に使った値）：確認済みでない（消費済み）、F&G 30以上の連続：0日"
                      " → Dの反映後：確認済みでない（消費済み）、0日", text)

    def test_the_break_of_the_record_is_in_the_detail(self):
        result = RESULTS["no_signal"]
        broken = dataclasses.replace(result, gap=True)
        self.assertIn("・前日までの記録が途切れたため、合図の準備を不明、連続を0日にしました（F&Gが0という意味ではありません）",
                      below(notice_of(broken)))


class ReadyLines(unittest.TestCase):
    """Review N-01: the body tells the state after D, so the detail names both the value that D was judged with and the
    state after D; the two never read as one."""
    AFTER = " → Dの反映後："
    STATE = {"ready": "できている（確認済み）", "used": "確認済みでない（消費済み）", "unknown": "不明"}

    def ready(self, name):
        found = [t for t in below(notice_of(RESULTS[name])) if t.startswith("・合図の準備")]
        self.assertEqual(len(found), 1, name)
        return found[0]

    def test_one_day_of_30_or_more_counts_up_in_the_state_after_the_day(self):
        self.assertEqual(self.ready("ready_one_day"),
                         "・合図の準備（Dの判定に使った値）：確認済みでない（消費済み）、F&G 30以上の連続：0日"
                         " → Dの反映後：確認済みでない（消費済み）、1日")

    def test_the_third_day_makes_it_ready_after_the_day(self):
        self.assertEqual(self.ready("ready_after_third_day"),
                         "・合図の準備（Dの判定に使った値）：確認済みでない（消費済み）、F&G 30以上の連続：2日"
                         " → Dの反映後：できている（確認済み）、3日")

    def test_the_before_and_after_come_from_the_judgment_and_the_state_after_the_day(self):
        for name, result in RESULTS.items():
            if isinstance(result, display.ErrorResult) or result.decision is None:
                continue
            before = {Tri.TRUE: self.STATE["ready"], Tri.FALSE: self.STATE["used"], Tri.UNKNOWN: self.STATE["unknown"]}
            want = "・合図の準備（Dの判定に使った値）：%s、F&G 30以上の連続：%d日%s%s、%d日" % (
                before[result.effective_armed], result.effective_streak, self.AFTER,
                before[result.next_state.armed], result.next_state.streak)
            self.assertEqual(self.ready(name), want, name)

    def test_the_body_and_the_after_value_of_the_detail_agree_on_every_day_with_a_record(self):
        seen = 0
        for name, result in RESULTS.items():
            if isinstance(result, display.ErrorResult) or result.decision is None:
                continue
            text = notice_of(result)
            top, ready = "\n".join(above(text)), self.ready(name)
            after = ready.split(self.AFTER)[1]
            counted = re.search(r"今は(\d+)日／3日", top)
            if counted:
                seen += 1
                self.assertEqual(after.split("、")[0], self.STATE["used"], name)
                self.assertEqual(after.split("、")[1], counted.group(1) + "日", name)
            if "合図は出せる状態です。" in top:
                seen += 1
                self.assertTrue(after.startswith(self.STATE["ready"]), name)
            if "出せる状態かは不明です" in top:
                seen += 1
                self.assertTrue(after.startswith(self.STATE["unknown"]), name)
        self.assertGreaterEqual(seen, 6)

    def test_a_morning_without_the_f_and_g_has_no_state_after_the_day(self):
        for name in NO_FG_NAMES:
            ready = self.ready(name)
            self.assertNotIn("Dの反映後", ready, name)
            self.assertTrue(ready.startswith("・合図の準備（Dの判定に使った値）："), name)
        self.assertNotIn("Dの反映後", "\n".join(below(notice_of(RESULTS["waiting_fg_trend"]))))

    def test_a_reference_day_says_reference_in_the_detail_and_never_that_it_holds(self):
        # review P-04 (R06): an unconfirmed rule is written as 参考・未確認, never as 成立
        bottom = below(notice_of(RESULTS["exfear_unconfirmed"]))[2]
        self.assertIn("極端恐怖：参考・未確認（", bottom)
        self.assertNotIn("極端恐怖：成立", bottom)
        self.assertIn("極端恐怖：成立（利用可能資金の100%）", below(notice_of(RESULTS["exfear_confirmed"]))[2])


class RealDays(unittest.TestCase):
    """N-05: the three days of the request, rebuilt; the new text is the file expected_texts.json (pasted in the result)."""

    def test_the_rebuild_of_the_day_of_the_14th_is_the_real_text_of_the_old_notice(self):
        # the check that the rebuild is the real day: the old text (090dfce) made from the same inputs is the text that was sent
        with open(os.path.join(HERE, "real_20261214_090dfce.txt"), encoding="utf-8") as f:
            sent = f.read().rstrip("\n")
        result, _sessions = REAL["dec14"]
        self.assertEqual("【SOXL日次】対象D=2026-12-14\n" + display.render_message(result), sent)

    def test_the_rebuild_of_the_day_of_the_19th_is_the_real_text_of_the_old_notice(self):
        with open(os.path.join(ROOT, "tests", "v2_ratio", "real_20261119_2c7320f.txt"), encoding="utf-8") as f:
            old = f.read().rstrip("\n").split("\n")
        result, _sessions = REAL["nov19"]
        body = [t for t in display.render_message(result).split("\n") if not t.startswith("▶ 投入比率")]
        self.assertEqual(body, old[1:])

    def test_the_new_texts(self):
        for name, (result, sessions) in REAL.items():
            self.assertEqual(notice_of(result, sessions), EXPECTED_TEXTS[name], name)

    def test_the_new_texts_in_the_words_of_the_request(self):
        top = above(EXPECTED_TEXTS["dec14"])
        self.assertEqual(top[:2], ["【SOXL 12/14(月)の判定】買い合図なし", TODAY + "このツールからの購入の合図はありません。**"])
        top = above(EXPECTED_TEXTS["nov19"])
        self.assertEqual(top[:3], ["【SOXL 11/19(木)の判定】買い合図あり：利用可能資金の100%",
                                   TODAY + "今夜の寄付きで購入する場合、利用可能資金の100%が目安です（比率だけ。株数・金額は手元で）。**",
                                   "手元で確かめること：保有株数／利用可能USD／未約定の注文"])
        top = above(EXPECTED_TEXTS["no_fg"])
        self.assertEqual(top[0], "【SOXL 12/15(火)の判定】F&G未記録のため未確定")


class NoPreviewHeading(unittest.TestCase):
    """N-07: what is sent holds no heading of the local preview; the copy of a dry run says it was not sent."""

    def test_no_notice_holds_the_preview_heading_or_the_old_first_line(self):
        for name, result in RESULTS.items():
            text = notice_of(result)
            self.assertNotIn(PREVIEW_HEAD, text, name)
            self.assertNotIn("ローカルプレビュー", text, name)
            self.assertNotIn("【SOXL日次】", text, name)
            self.assertEqual(live_text(text), text, name)

    def test_the_halt_and_the_error_hold_none_either(self):
        for text in (N.compose_error_notice(R.D, "run_args_invalid", "RunError").text,
                     N.compose_notice(A.RunReport(A.STALE, R.D, (), None, "x", code="run_session_unconfirmed"), SESSIONS,
                                      NOW).text):
            self.assertNotIn("ローカルプレビュー", text)
            self.assertEqual(live_text(text), text)


class Values(unittest.TestCase):
    """The new value of a report: the plain parts."""

    def plain(self):
        return display.plain_notice(RESULTS["no_signal"])

    def test_plain_is_optional_part_of_equality_and_only_of_a_done_report(self):
        base = A.RunReport(A.DONE, R.D, (), "PREPARED", "text")
        self.assertIsNone(base.plain)
        with_plain = A.RunReport(A.DONE, R.D, (), "PREPARED", "text", plain=self.plain())
        self.assertNotEqual(base, with_plain)
        self.assertEqual(with_plain, A.RunReport(A.DONE, R.D, (), "PREPARED", "text", plain=self.plain()))
        for outcome in (A.STALE, A.STOPPED):
            with self.assertRaises(ValueError):
                A.RunReport(outcome, R.D, (), None, "text", code="c", plain=self.plain())
        self.assertNotIn("今日すること", repr(with_plain))

    def test_the_parts_are_checked(self):
        good = self.plain()
        for bad in (None, "text", ("a", ("b",), (), ("c",)), good._replace(heading="a\nb"), good._replace(heading=""),
                    good._replace(heading=" a"), good._replace(body=()), good._replace(body=("a\nb",)),
                    good._replace(body=["a"]), good._replace(body=("a", "")), good._replace(detail=()),
                    good._replace(detail=("a ",)), good._replace(notes=["a"]), good._replace(notes=("a\r",)),
                    good._replace(heading="a\x00b")):
            if bad is None:
                continue
            with self.assertRaises(ValueError, msg=repr(bad)):
                A.RunReport(A.DONE, R.D, (), "PREPARED", "text", plain=bad)

    def test_every_plain_part_the_display_makes_is_accepted(self):
        for name, result in RESULTS.items():
            A.RunReport(A.DONE, result.d or R.D, (), "PREPARED", "text", plain=display.plain_notice(result))

    def test_a_done_report_without_the_parts_is_refused_by_compose(self):
        with self.assertRaises(N.NotifyError):
            N.compose_notice(A.RunReport(A.DONE, R.D, (), "PREPARED", "text"), SESSIONS, NOW)

    def test_compose_does_not_read_the_message_text(self):
        report = A.RunReport(A.DONE, R.D, (), "PREPARED", "▶ 投入比率：**利用可能資金の100%**\n買い合図あり",
                             plain=self.plain())
        text = N.compose_notice(report, SESSIONS, NOW).text
        self.assertNotIn("投入比率", text)
        self.assertNotIn("買い合図あり", text)
        self.assertEqual(text.split("\n")[0], "【SOXL 1/9(金)の判定】買い合図なし")


class EndToEnd(H.Case):
    """The real chain: run_morning -> compose_notice -> the outbox and the sender (a double)."""

    def world(self, per_date, base):
        self.w = H.P.World(0, per_date=per_date)
        for i in (1, 2, 3):
            self.w.ledger.append(H.P.obs("R%d" % i, H.D[i], base))

    def test_a_signal_morning_sends_the_notice_that_the_report_gives(self):
        self.world({H.D[3]: dict(soxx=110.0, rsi=56.0, shd=1.0, prev_rsi=54.0)}, 35.0)
        now = H.now_at(H.D[3])
        reference = self.reference(now)
        self.assertEqual(reference.plain.heading, "【SOXL %sの判定】買い合図あり：利用可能資金の25%%（条件つき）" % H.label(H.D[3]))
        report = self.job(now)
        self.assertEqual((report.delivery, report.kind, report.d, report.exit_code), ("SENT", "morning", H.D[3], 0))
        self.assertEqual(self.last_text(), H.morning_text(reference))
        lines = self.last_text().splitlines()
        self.assertEqual(lines[1], TODAY + "今夜の寄付きで購入する場合、利用可能資金の25%が目安です。0株のとき、または全売却から"
                                   "3セッション以上空けた再参加のときだけです（手元で確かめてください）。**")
        self.assertNotIn("ローカルプレビュー", self.last_text())

    def test_a_morning_with_a_gap_has_the_gap_lines_above_the_separator(self):
        for i in (1, 3):
            self.w.ledger.append(H.P.obs("R%d" % i, H.D[i], 35.0))
        now = H.now_at(H.D[3])
        reference = self.reference(now)
        self.assertTrue(any(c.gap for c in reference.consumed))
        self.job(now)
        lines = self.last_text().splitlines()
        self.assertIn("【今回の追いつきで見つかった欠測】", lines[:lines.index(SEP)])
        # review P-04 (R11): the sessions without a record are named, above the separator
        skipped = [x for c in reference.consumed if c.gap for x in c.skipped_sessions]
        self.assertTrue(skipped)
        for date in skipped:
            self.assertTrue(any("記録の無いセッション" in t and date in t for t in lines[:lines.index(SEP)]), date)
        self.assertEqual(self.last_text(), H.morning_text(reference))
        for word in INTERNAL:
            self.assertNotIn(word, "\n".join(lines[:lines.index(SEP)]), word)

    def test_a_stale_morning_and_the_error_morning_say_the_same_heading_and_today_line(self):
        S, P, D = H.S, H.P, H.D
        self.w = P.World(0, unconfirmed=(D[4],))
        S.decide(self.w, [1, 2, 3])
        self.job(H.now_at(D[4]))
        halt = self.last_text().splitlines()
        self.setUp()
        S.decide(self.w, [1])
        with self.assertRaises(ZeroDivisionError):
            self.job(H.now_at(D[2]), series=H.RaisingSeries(ZeroDivisionError("x")))
        error = self.last_text().splitlines()
        self.assertEqual(halt[0][:5], error[0][:5])
        self.assertEqual(halt[0].split("】", 1)[1], error[0].split("】", 1)[1])
        self.assertEqual(halt[1], error[1])
        self.assertEqual(halt[1], HALT_TODAY)


class Unchanged(unittest.TestCase):
    """N-02: the same inputs give the same state, digest, outbox keys, delivery and exit code as 090dfce."""

    def test_the_facts_of_whole_mornings_are_those_of_the_code_start(self):
        now = json.loads(json.dumps(C.facts(ROOT)))
        self.assertEqual(sorted(now), sorted(GOLDEN))
        for name in sorted(GOLDEN):
            self.assertEqual(now[name], GOLDEN[name], name)

    def test_the_golden_has_the_things_that_must_not_change(self):
        for name, one in GOLDEN.items():
            first = one["first"]
            self.assertTrue(first["outbox"], name)
            self.assertTrue(first["claims"], name)
            self.assertTrue(first["history"], name)
        self.assertEqual(GOLDEN["no_signal"]["first"]["job"][:4], ["DONE", "morning", "2026-03-05", "SENT"])
        self.assertEqual(GOLDEN["stale"]["first"]["job"][-2:], ["run_session_unconfirmed", 1])
        self.assertEqual(GOLDEN["error"]["first"]["raised"], "ZeroDivisionError")
        self.assertEqual(GOLDEN["no_signal"]["second"]["job"][3], "SKIPPED_CLAIMED")


if __name__ == "__main__":
    unittest.main()
