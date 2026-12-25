import unittest
from unittest import mock

from ai_visibility import crawlers
from ai_visibility.crawlers import is_allowed


class RobotsTests(unittest.TestCase):
    def test_partial_disallow_is_not_a_block(self):
        r = "User-agent: GPTBot\nAllow: /\n\nUser-agent: *\nDisallow: /admin/\n"
        self.assertTrue(is_allowed(r, "GPTBot"))
        self.assertTrue(is_allowed(r, "ClaudeBot"))

    def test_wildcard_block_applies_to_everyone(self):
        self.assertFalse(is_allowed("User-agent: *\nDisallow: /", "ClaudeBot"))

    def test_own_group_beats_wildcard(self):
        r = "User-agent: *\nDisallow: /\n\nUser-agent: GPTBot\nDisallow: /private/\n"
        self.assertTrue(is_allowed(r, "GPTBot"))
        self.assertFalse(is_allowed(r, "CCBot"))

    def test_case_comments_and_shared_groups(self):
        r = "\ufeffuser-agent: gptbot # openai\nUser-Agent: CCBot\ndisallow: / # all\n"
        self.assertFalse(is_allowed(r, "GPTBot"))
        self.assertFalse(is_allowed(r, "CCBot"))
        self.assertTrue(is_allowed(r, "ClaudeBot"))

    def test_empty_disallow_ties_and_wildcards(self):
        self.assertTrue(is_allowed("User-agent: *\nDisallow:", "GPTBot"))
        self.assertTrue(is_allowed("User-agent: *\nDisallow: /\nAllow: /", "GPTBot"))
        self.assertFalse(is_allowed("User-agent: *\nDisallow: /*", "GPTBot"))
        self.assertTrue(is_allowed("User-agent: *\nDisallow: /\nAllow: /$", "GPTBot"))
        self.assertTrue(is_allowed("", "GPTBot"))


class AuditTests(unittest.TestCase):
    def run_audit(self, robots, llms=(404, "", "")):
        with mock.patch.object(crawlers, "_get", side_effect=[robots, llms]):
            return crawlers.audit("example.com")

    def test_missing_file_means_allowed(self):
        a = self.run_audit((404, "", ""))
        self.assertTrue(all(b["allowed"] is True for b in a["bots"]))

    def test_no_answer_is_unknown_not_allowed(self):
        for status in (0, 503):
            a = self.run_audit((status, "", ""))
            self.assertTrue(all(b["allowed"] is None for b in a["bots"]))

    def test_html_error_page_is_not_llms_txt(self):
        a = self.run_audit((404, "", ""), (200, "text/html", "<!doctype html><title>Not found</title>"))
        self.assertFalse(a["llms_txt"])


if __name__ == "__main__":
    unittest.main()
