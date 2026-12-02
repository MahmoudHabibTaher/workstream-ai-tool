"""Case links in evidence: scaffolding, parsing and checking them."""

from __future__ import annotations

import unittest

from tests.helpers import evidence_text
from workstream import evidence


class LinkTests(unittest.TestCase):
    TASK = {"id": "T1", "acceptance": [
        {"text": "closing a decision", "cases": [
            {"id": "C1", "case": "close D002 -> still held"},
            {"id": "C2", "case": "close D003 -> released"}]},
        "make test passes"]}

    @staticmethod
    def text(*links: str) -> str:
        lines = "".join(f"   {line}\n" for line in links)
        return ("- **Status:** done\n\n## Acceptance\n\n1. closing a decision\n"
                f"{lines}2. make test passes -> `OK`\n\n## Proposed decisions\n\nNone.\n")

    def problems(self, *links: str) -> list[str]:
        return evidence.problems(self.text(*links), self.TASK)

    def test_the_skeleton_is_refused_until_every_link_is_filled(self) -> None:
        text = evidence.skeleton(self.TASK)
        links = [line for line in text.splitlines() if line.startswith("   - ")]
        self.assertEqual(links, ["   - C1 -> {{test id}}", "   - C2 -> {{test id}}"])
        text = text.replace("{{done, or blocked (the reason)}}", "done")
        text = text.replace("{{command and quoted output}}", "`OK`")
        for case_id in ("C1", "C2"):
            self.assertIn("placeholder", evidence.problems(text, self.TASK)[0])
            text = text.replace(f"{case_id} -> {{{{test id}}}}", f"{case_id} -> t.test_{case_id}")
        self.assertEqual(evidence.problems(text, self.TASK), [])
        # Both case texts hold an arrow, and neither got into the links.
        self.assertEqual(evidence.parse(text)["links"], {"C1": ["t.test_C1"], "C2": ["t.test_C2"]})

    def test_an_arrow_in_the_items_own_text_is_not_a_link(self) -> None:
        task = {"id": "T1", "acceptance": [{"text": "- C1 -> x", "cases": [
            {"id": "C1", "case": "a -> b"}]}]}
        text = evidence.skeleton(task).replace("{{test id}}", "t.one")
        self.assertEqual(evidence.parse(text)["links"], {"C1": ["t.one"]})

    def test_a_case_with_two_tests_keeps_both_in_or_out_of_backticks(self) -> None:
        links = ("- C1 -> tests.test_x.Class.test_y", "- C1 -> `tests/x.py::test_z`",
                 "- C2 -> pkg.Foo#bar")
        self.assertEqual(self.problems(*links), [])
        self.assertEqual(evidence.parse(self.text(*links))["links"], {
            "C1": ["tests.test_x.Class.test_y", "tests/x.py::test_z"], "C2": ["pkg.Foo#bar"]})

    def test_a_case_with_no_link_or_an_empty_one_is_reported(self) -> None:
        for links in (["- C1 -> t.one"], ["- C1 -> t.one", "- C2 ->"],
                      ["- C1 -> t.one", "- C2 -> ``"]):
            with self.subTest(links=links):
                found = self.problems(*links)
                self.assertEqual(len(found), 1, found)
                self.assertIn("case C2 has no test linked", found[0])

    def test_a_link_to_an_unknown_case_is_reported(self) -> None:
        self.assertEqual(self.problems("- C1 -> t.one", "- C2 -> t.two", "- C9 -> t.nine"),
                         ["a test is linked to C9, which isn't a case of this task"])

    def test_an_unsafe_id_is_reported(self) -> None:
        for test in ("-k", "`--flag`", "t.one t.two", "t.'one'", 't."one"', "t.$HOME", "$(id)",
                     "t;id", "t`id`", "t|id", "t&id", "t\\n", "t*", "t.oné"):
            with self.subTest(test=test):
                found = self.problems("- C1 -> t.one", f"- C2 -> {test}")
                self.assertEqual(len(found), 1, found)
                self.assertIn("case C2 links", found[0])
                self.assertIn("isn't a usable test id", found[0])

    def test_an_item_without_cases_still_needs_a_quote(self) -> None:
        text = self.text("- C1 -> t.one", "- C2 -> t.two").replace(" -> `OK`", "")
        self.assertEqual(evidence.problems(text, self.TASK),
                         ["acceptance item 2 has nothing quoted after `->`"])

    def test_a_task_without_cases_has_no_links_to_check(self) -> None:
        text = evidence_text("T1").replace("`ok`", "`ok`\n   - C9 -> a b")
        self.assertEqual(evidence.problems(text, {"id": "T1", "acceptance": ["item 1"]}), [])


if __name__ == "__main__":
    unittest.main()
