"""REC-03 (acceptance 6, N-04, RP-03): the real opener of the record against a small HTTP server on 127.0.0.1.

The opener is make_opener({}) (the production redirect handler, with the proxies of the environment left out so that the
request goes to 127.0.0.1 and nowhere else); the production opener make_opener() is checked to hold the same handler. Nothing
leaves the machine: the sockets are real only inside `loopback` and connect only to 127.0.0.1."""
import unittest
import urllib.request

import rec_helpers as T
from v2_record import form as F


class Loopback(unittest.TestCase):
    ANSWERS = {"/ok": (200, {}), "/moved": (302, {"Location": "/ok"}), "/see": (303, {"Location": "/ok"}),
               "/temp": (307, {"Location": "/ok"}), "/broken": (500, {}), "/gone": (404, {})}

    def post(self, path):
        opener = F.make_opener({})
        with T.loopback(self.ANSWERS) as (base, seen):
            word = F.post(opener.open, base + path, b"entry.1=x&entry.2=%E6%97%A5")
        return word, seen

    def test_a_200_is_a_success_and_the_body_arrives_as_sent(self):
        word, seen = self.post("/ok")
        self.assertIsNone(word)
        self.assertEqual(seen, [("POST", "/ok", b"entry.1=x&entry.2=%E6%97%A5")])

    def test_a_redirect_is_never_followed(self):
        for path in ("/moved", "/see", "/temp"):
            word, seen = self.post(path)
            self.assertEqual(word, "redirect", path)
            self.assertEqual([s[1] for s in seen], [path])          # the server saw one request: /ok was never asked

    def test_other_statuses(self):
        self.assertEqual(self.post("/broken")[0], "http_500")
        self.assertEqual(self.post("/gone")[0], "http_404")

    def test_the_default_opener_of_urllib_would_have_followed(self):
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with T.loopback(self.ANSWERS) as (base, seen):
            word = F.post(opener.open, base + "/moved", b"a=b")
        self.assertEqual([s[1] for s in seen], ["/moved", "/ok"])      # what the dedicated opener prevents
        self.assertEqual(word, "redirect")          # and the second guard: a 200 of another URL is not a success

    def test_nothing_but_127_0_0_1_can_be_reached_inside_the_loopback(self):
        import socket
        with T.loopback(self.ANSWERS):
            with self.assertRaises(AssertionError):
                socket.create_connection(("192.0.2.1", 80), timeout=1)


class Handlers(unittest.TestCase):
    def kinds(self, opener):
        return [type(h) for h in opener.handlers]

    def test_the_production_opener_has_the_no_redirect_handler_and_not_the_default_one(self):
        for opener in (F.make_opener(), F.make_opener({})):
            kinds = self.kinds(opener)
            self.assertIn(F.NoRedirect, kinds)
            self.assertNotIn(urllib.request.HTTPRedirectHandler, kinds)
            self.assertEqual(len([k for k in kinds if issubclass(k, urllib.request.HTTPRedirectHandler)]), 1)

    def test_only_the_proxies_differ(self):
        self.assertEqual(sorted(k.__name__ for k in self.kinds(F.make_opener()) if k is not urllib.request.ProxyHandler),
                         sorted(k.__name__ for k in self.kinds(F.make_opener({})) if k is not urllib.request.ProxyHandler))
        self.assertNotIn(urllib.request.ProxyHandler, self.kinds(F.make_opener({})))     # no proxy at all

    def test_the_entry_uses_the_production_opener_by_default(self):
        import inspect
        source = inspect.getsource(T.E.main)
        self.assertIn("F.make_opener().open", source)


if __name__ == "__main__":
    unittest.main()
