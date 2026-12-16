"""REC-06 (acceptance 10): no secret, URL, form id, entry number, response body or exception text in anything the record
writes: the standard output, the Actions summary, the mark files, the commit messages and authors of v2-record."""
import re
import unittest
from unittest import mock

import rec_helpers as T

E, M = T.E, T.M


class Secrets(T.WorldCase, unittest.TestCase):
    def texts_of(self, c, result):
        out = [result.text, result.summary or ""]
        for name in c.names(M.REF):
            data = c.blob(M.REF, name).decode("ascii")
            out.append(name + re.sub(r"[0-9a-f]{64}", "<hash>", data))      # a hash may hold any digits
        out += c.subjects(M.REF)
        return out

    def assertClean(self, c, result, label):
        for text in self.texts_of(c, result):
            self.assertEqual(T.leaks(text), [], (label, text[:200]))
        self.assertEqual(result.text.strip(), (result.summary or "").strip(), label)   # the summary is the same record

    def test_a_good_run(self):
        c = self.copy()
        result = c.run()
        self.assertEqual(result.code, 0)
        self.assertClean(c, result, "good")
        self.assertIn("### v2_record", result.text)

    def test_every_failure_of_a_post(self):
        for behaviour in ("302", "e302", "200_elsewhere", "e404", "e500", "timeout", "url_timeout", "refused", "other"):
            c = self.copy()
            form = T.FakeForm()
            form.behaviours = ["200", behaviour]
            result = c.run(form=form)
            self.assertEqual(result.code, 1, behaviour)
            self.assertClean(c, result, behaviour)

    def test_a_config_error(self):
        c = self.copy()
        result = c.run(prefill_text=T.PREFILL.replace("docs.google.com", "docs.google.com." + T.FORM_MARK))
        self.assertEqual(result.kv["record.failed"], "record_config_invalid")
        self.assertClean(c, result, "config")

    def test_an_unexpected_exception_shows_its_type_name_only(self):
        c = self.copy()

        def boom(*args, **kwargs):
            raise RuntimeError("SECRETFORM_ " + T.PREFILL + " " + T.BODY_MARK + " " + c.path)
        with mock.patch.object(T.F, "post", boom):
            result = c.run()
        self.assertEqual(result.code, 1)
        self.assertIn("- failed: RuntimeError", result.text)
        self.assertClean(c, result, "exception")

    def test_a_git_failure_with_the_remote_path_in_its_output(self):
        c = self.copy()
        c.hook("pre-receive", 'echo "SECRETPATH $PWD %s" >&2; exit 1' % T.PREFILL.replace("&", ""))
        result = c.run()
        self.assertEqual(result.kv["record.failed"], "push_rejected")
        self.assertClean(c, result, "git")

    def test_the_commits_carry_the_fixed_author_and_no_secret(self):
        c = self.copy()
        c.run()
        for line in c.subjects(M.REF):
            subject, name, email = line.split("\0")
            self.assertRegex(subject, r"^v2 record [0-9]{4}-[0-9]{2}-[0-9]{2}$")
            self.assertEqual((name, email), ("v2-runner", "runner@invalid"))

    def test_the_config_and_its_errors_never_show_their_values(self):
        config = T.F.parse_prefill(T.PREFILL)
        self.assertEqual((repr(config), str(config)), ("FormConfig()", "FormConfig()"))
        self.assertFalse(hasattr(config, "__dict__"))


if __name__ == "__main__":
    unittest.main()
