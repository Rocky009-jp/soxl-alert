"""REC-02 (acceptance 4, 5): the prefilled link of the secret, and one POST through a fake opener."""
import socket
import unittest
import urllib.parse

import rec_helpers as T
from v2_record import form as F
from v2_record import rows as RW

ROW = {k: "v-" + k for k in RW.KEYS}


class Prefill(unittest.TestCase):
    def assertInvalid(self, text, field):
        with self.assertRaises(RW.RecordError) as caught:
            F.parse_prefill(text)
        self.assertEqual((caught.exception.code, caught.exception.field), ("record_config_invalid", field))
        self.assertEqual(T.leaks(str(caught.exception) + repr(caught.exception)), [])

    def test_the_link_of_google_s_prefill_is_read(self):
        config = F.parse_prefill(T.PREFILL)
        self.assertEqual(config.url, T.FORM_URL)
        self.assertEqual(repr(config), "FormConfig()")
        pairs = urllib.parse.parse_qsl(config.body(ROW).decode("ascii"), strict_parsing=True)
        self.assertEqual(pairs, [(T.ENTRIES[k], "v-" + k) for k in RW.KEYS])        # every key, in the order of KEYS

    def test_the_order_of_the_link_does_not_matter_and_usp_is_ignored(self):
        order = list(reversed(RW.KEYS))
        for extra in ("", "usp=pp_url&", "usp=pp_url&hl=ja&"):
            config = F.parse_prefill(T.prefill(order=order, extra=extra))
            pairs = urllib.parse.parse_qsl(config.body(ROW).decode("ascii"))
            self.assertEqual([p[0] for p in pairs], [T.ENTRIES[k] for k in RW.KEYS])
        self.assertEqual(F.parse_prefill("  " + T.PREFILL + "\n").url, T.FORM_URL)          # a pasted newline

    def test_empty_or_missing(self):
        for text in (None, "", "   ", 5):
            self.assertInvalid(text, "missing")

    def test_host_scheme_and_path(self):
        good = T.PREFILL
        self.assertInvalid(good.replace("https://", "http://"), "scheme")
        self.assertInvalid(good.replace("docs.google.com", "docs.google.com.example.org"), "host")
        self.assertInvalid(good.replace("docs.google.com", "evil.example"), "host")
        self.assertInvalid(good.replace("docs.google.com", "docs.google.com:443"), "host")
        self.assertInvalid(good.replace("docs.google.com", "user@docs.google.com"), "host")
        self.assertInvalid(good.replace("docs.google.com", "DOCS.google.com"), "host")
        self.assertInvalid("https://forms.gle/" + T.FORM_MARK + "abc", "host")
        self.assertInvalid(good.replace("/forms/d/e/" + T.FORM_ID + "/viewform", "/forms/d/" + T.FORM_ID + "/edit"), "path")
        self.assertInvalid(good.replace("/viewform", "/formResponse"), "path")
        self.assertInvalid(good.replace("/forms/d/e/", "/forms/u/0/d/e/"), "path")
        self.assertInvalid(good.replace(T.FORM_ID, "short"), "path")
        self.assertInvalid(good.replace(T.FORM_ID, "abc/def" + T.FORM_ID), "path")
        self.assertInvalid(good + " x", "characters")
        self.assertInvalid(good.replace("=d&", "=日&"), "characters")

    def test_keys_and_entries(self):
        keys = dict(T.ENTRIES)
        self.assertInvalid(T.prefill(order=list(RW.KEYS)[:-1]), "key_missing")
        self.assertInvalid(T.prefill(order=list(RW.KEYS) + ["notice"], keys=keys), "entry_repeated")
        repeated = dict(keys, notice=keys["bstar"])
        self.assertInvalid(T.prefill(keys=repeated), "entry_repeated")
        self.assertInvalid(T.prefill(extra="entry.123=d&"), "key_repeated")
        self.assertInvalid(T.prefill(extra="entry.123=other&"), "key_unknown")
        self.assertInvalid(T.prefill(extra="entry.123=&"), "key_unknown")
        self.assertInvalid(T.prefill(extra="entry.abc=d&"), "entry")
        self.assertInvalid(T.prefill(extra="entry.1_sentinel=&"), "entry")
        self.assertInvalid(T.PREFILL.split("?")[0], "key_missing")

    def test_the_keys_of_the_design(self):
        self.assertEqual(len(RW.KEYS), 17)
        self.assertEqual(len(set(RW.KEYS)), 17)


class Post(unittest.TestCase):
    def post(self, *behaviours):
        form = T.FakeForm()
        form.behaviours = list(behaviours)
        word = F.post(form, T.FORM_URL, b"a=b")
        return word, form

    def test_an_http_200_of_the_requested_url_is_the_only_success(self):
        word, form = self.post("200")
        self.assertIsNone(word)
        r = form.requests[0]
        self.assertEqual((r["url"], r["method"], r["timeout"], r["data"]), (T.FORM_URL, "POST", 15, b"a=b"))
        self.assertEqual(r["headers"]["content-type"], "application/x-www-form-urlencoded")

    def test_the_failures_and_their_words(self):
        table = (("201", "http_201"), ("302", "redirect"), ("200_elsewhere", "redirect"), ("e302", "redirect"),
                 ("e303", "redirect"), ("e404", "http_404"), ("e429", "http_429"), ("e500", "http_500"),
                 ("timeout", "timeout"), ("url_timeout", "timeout"), ("refused", "url_error"), ("other", "other"))
        for behaviour, want in table:
            word, _ = self.post(behaviour)
            self.assertEqual(word, want, behaviour)
            self.assertIn(word, F.POST_WORDS + tuple("http_%03d" % n for n in range(100, 600)))

    def test_socket_errors_are_words(self):
        for error, want in ((ConnectionResetError(), "url_error"), (socket.gaierror(-2, "x"), "url_error"),
                            (TimeoutError(), "timeout"), (ValueError("x"), "other")):
            self.assertEqual(F.word_of(error), want)


if __name__ == "__main__":
    unittest.main()
