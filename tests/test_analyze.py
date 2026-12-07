import unittest

from ai_visibility.analyze import Entity, Result, analyze, summarize, score


BRAND = Entity("Acme", aliases=["Acme Inc"], domain="acme.com")
COMPS = [Entity("Globex"), Entity("Initech", domain="initech.io")]


class AnalyzeTests(unittest.TestCase):
    def test_mention_rank_and_citation(self):
        text = "1. Globex - big.\n2. Acme - great value (see https://www.acme.com/pricing).\n3. Initech"
        out = analyze(text, [], BRAND, COMPS)
        self.assertTrue(out["mentioned"])
        self.assertEqual(out["rank"], 2)
        self.assertTrue(out["cited"])
        self.assertEqual(out["competitors"], ["Globex", "Initech"])
        self.assertEqual(out["score"], 50 + 20 + 20)

    def test_not_mentioned(self):
        out = analyze("Try Globex or Initech.", [], BRAND, COMPS)
        self.assertFalse(out["mentioned"])
        self.assertIsNone(out["rank"])
        self.assertEqual(out["score"], 0)

    def test_word_boundaries(self):
        # "Acmeville" must not count as a mention of "Acme"
        self.assertFalse(analyze("Visit Acmeville today", [], BRAND, COMPS)["mentioned"])
        self.assertTrue(analyze("acme is fine", [], BRAND, COMPS)["mentioned"])

    def test_citation_from_provider_sources(self):
        out = analyze("Globex is popular.", ["https://blog.acme.com/post"], BRAND, COMPS)
        self.assertTrue(out["cited"])
        self.assertFalse(out["mentioned"])
        self.assertEqual(out["score"], 20)

    def test_lookalike_domain_is_not_a_citation(self):
        out = analyze("Acme", ["https://notacme.com/"], BRAND, COMPS)
        self.assertFalse(out["cited"])

    def test_score_positions(self):
        self.assertEqual(score(True, 1, False), 80)
        self.assertEqual(score(True, 3, False), 60)
        self.assertEqual(score(True, 7, True), 75)

    def test_summary(self):
        a = Result("ChatGPT", "m", "q1", 1, mentioned=True, rank=1, score=80, competitors=["Globex"])
        b = Result("ChatGPT", "m", "q2", 1, mentioned=False, score=0, competitors=["Globex"])
        c = Result("Claude", "m", "q1", 1, error="boom")
        s = summarize([a, b, c], BRAND, COMPS)
        self.assertEqual(s.answered, 2)
        self.assertEqual(s.visibility_score, 40.0)
        self.assertEqual(s.mention_rate, 50.0)
        self.assertEqual(s.share_of_voice["Acme"], round(100 / 3, 1))
        self.assertEqual(s.by_prompt["q2"]["mention_rate"], 0.0)


if __name__ == "__main__":
    unittest.main()
