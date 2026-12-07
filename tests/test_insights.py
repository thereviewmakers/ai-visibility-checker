import unittest

from ai_visibility.analyze import Entity, Result
from ai_visibility.insights import build, names_in_answer
from ai_visibility.suggest import _first_json, guess_brand, template_prompts

ANSWER = """Here are some great options:

1. **Austin Family Dentistry** - known for gentle care.
2. **Lone Star Smiles**: modern clinic.
3. Capitol Dental Care - affordable.

**Pros:** easy booking
- Key features: lots
"""


class InsightTests(unittest.TestCase):
    def test_names_from_lists(self):
        names = names_in_answer(ANSWER)
        self.assertEqual(names[:3], ["Austin Family Dentistry", "Lone Star Smiles", "Capitol Dental Care"])
        self.assertNotIn("Pros", names)

    def test_build(self):
        brand = Entity("Bright Smile", domain="brightsmile.com")
        comps = [Entity("Lone Star Smiles")]
        r1 = Result("ChatGPT", "m", "best dentist in Austin?", 1, answer=ANSWER, competitors=["Lone Star Smiles"],
                    citations=["https://www.yelp.com/biz/x", "https://brightsmile.com/"])
        r2 = Result("Perplexity", "m", "affordable dentist?", 1, answer="Bright Smile is great.", mentioned=True, rank=1,
                    citations=["https://www.yelp.com/a"])
        ins = build([r1, r2], brand, comps)
        self.assertEqual(ins.missed, 1)
        self.assertEqual(dict(ins.instead)["Lone Star Smiles"], 1)
        self.assertIn("Austin Family Dentistry", dict(ins.instead))
        self.assertEqual(ins.sources[0], ("yelp.com", 2))  # own domain excluded
        self.assertEqual(ins.missed_prompts, ["best dentist in Austin?"])
        self.assertTrue(any("Yelp" in a for a in ins.actions))
        self.assertTrue(any("best dentist in Austin?" in a for a in ins.actions))

    def test_nothing_missed(self):
        brand = Entity("Acme")
        r = Result("ChatGPT", "m", "q", 1, answer="Acme", mentioned=True, rank=1)
        self.assertEqual(build([r], brand, []).missed, 0)


class SuggestTests(unittest.TestCase):
    def test_json_from_chatty_answer(self):
        d = _first_json('Sure! ```json\n{"brand": "Acme", "prompts": ["a {b}?"]}\n``` hope it helps')
        self.assertEqual(d["brand"], "Acme")

    def test_guess_brand(self):
        self.assertEqual(guess_brand({"title": "Reputation Management | The Review Makers", "site_name": ""}), "The Review Makers")
        self.assertEqual(guess_brand({"title": "", "site_name": "Acme Co"}), "Acme Co")

    def test_templates(self):
        qs = template_prompts("dentist", "Austin", ["Lone Star Smiles"], 7)
        self.assertEqual(len(qs), 7)
        self.assertIn("What is the best dentist in Austin?", qs)
        self.assertIn("What is a good alternative to Lone Star Smiles?", qs)


if __name__ == "__main__":
    unittest.main()
