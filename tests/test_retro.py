"""`ws retro -w <id>`: the digest of what a workstream left behind, each entry with its task."""

from __future__ import annotations

import json

from tests.helpers import evidence_text
from tests.test_settle import SettleTestCase
from workstream import audit, retro


class RetroTestCase(SettleTestCase):
    def digest(self) -> dict:
        return json.loads(self.ok("retro", "-w", "alpha", "--json"))

    def section(self, out: str, heading: str) -> str:
        """The lines under one `## heading` of the text output, up to the next heading."""
        start = out.index(f"## {heading}\n")
        end = out.find("\n## ", start + 1)
        return out[start:end if end != -1 else len(out)]


class GotchaTests(RetroTestCase):
    def test_c1_a_gotcha_is_listed_and_none_is_not(self) -> None:
        self.arrange(self.t("T1"), self.t("T2", 20))
        one, two = self.claim("T1", "T2")
        self.finish(one, "T1", evidence=evidence_text(
            "T1", gotchas="The fixture leaks a temp dir."))
        self.finish(two, "T2")
        self.ok("settle", "T1", "T2")
        found = self.digest()["gotchas"]
        self.assertEqual(found, [{"task": "T1", "text": "The fixture leaks a temp dir."}])
        section = self.section(self.ok("retro", "-w", "alpha"), "Gotchas and follow-ups")
        self.assertIn("- T1: The fixture leaks a temp dir.", section)
        self.assertNotIn("T2", section)


class BlockedTests(RetroTestCase):
    def test_c2_a_blocked_reason_survives_the_task_landing(self) -> None:
        self.arrange(self.t("T1"))
        where = self.work(evidence="# T1\n\n- **Status:** blocked (needs a key)\n",
                          run_verify=False)
        self.ok("settle", "T1")
        self.finish(where, "T1", files={"more.txt": "x"})
        self.ok("settle", "T1")
        self.assertEqual(self.by_id("T1")["status"], "done")
        self.assertIsNone(self.by_id("T1")["blockedReason"])
        self.assertEqual(self.digest()["blocked"], [{"task": "T1", "text": "needs a key"}])
        section = self.section(self.ok("retro", "-w", "alpha"), "Blocked reasons")
        self.assertIn("- T1: needs a key", section)


class DecisionTests(RetroTestCase):
    def test_c3_a_tasks_decision_is_listed_and_the_users_is_not(self) -> None:
        self.arrange(self.t("T1"))
        self.work(evidence=evidence_text("T1", proposals="### P1: cache the parse\n"
                                                         "Faster. Rejected: reparse."))
        self.ok("settle", "T1")
        self.ok("decide", "ship weekly", "--why", "Owner's call.", "--by", "user", "-w",
                "alpha", "--commit")
        found = self.digest()["decisions"]
        self.assertEqual(found, [{"task": "T1", "text": "D001: cache the parse"}])
        section = self.section(self.ok("retro", "-w", "alpha"), "Decisions proposed by tasks")
        self.assertIn("- T1: D001: cache the parse", section)
        self.assertNotIn("ship weekly", section)


class RefusalTests(RetroTestCase):
    def test_c4_a_refused_settle_is_listed_with_its_failed_gate(self) -> None:
        self.arrange(self.t("T1"))
        self.work(run_verify=False)
        code, out, err = self.ws("settle", "T1")
        self.assertEqual(code, 1, out + err)
        self.assertEqual(self.git("status", "--porcelain"), "")
        found = self.digest()["refusals"]
        self.assertEqual([e["task"] for e in found], ["T1"])
        self.assertIn("gates failed", found[0]["text"])
        self.assertIn("verify commands passed: never run", found[0]["text"])
        section = self.section(self.ok("retro", "-w", "alpha"), "Settle refusals")
        self.assertIn("- T1: ", section)
        self.assertIn("verify commands passed", section)
        self.assertTrue(retro.refusals_path(self.project(), "alpha").exists())
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_a_dry_run_records_nothing(self) -> None:
        self.arrange(self.t("T1"))
        self.work(run_verify=False)
        self.ws("settle", "T1", "--dry-run")
        self.assertEqual(self.digest()["refusals"], [])


class BriefAndEmptyTests(RetroTestCase):
    def test_c5_a_brief_over_budget_is_listed_with_its_tokens(self) -> None:
        long = "word " * (audit.BRIEF_BUDGET * 2)
        self.arrange(self.t("T1"), task_with(self.t("T2", 20), acceptance=[long.strip()]))
        found = self.digest()["briefs"]
        self.assertEqual([e["task"] for e in found], ["T2"])
        self.assertGreater(found[0]["tokens"], audit.BRIEF_BUDGET)
        self.assertEqual(found[0]["budget"], audit.BRIEF_BUDGET)
        section = self.section(self.ok("retro", "-w", "alpha"), "Briefs over budget")
        self.assertIn(f"- T2: {found[0]['tokens']} tokens of {audit.BRIEF_BUDGET}", section)

    def test_c5_with_nothing_to_report_each_section_says_none(self) -> None:
        self.arrange(self.t("T1"))
        out = self.ok("retro", "-w", "alpha")
        for heading in retro.HEADINGS.values():
            self.assertEqual(self.section(out, heading).split("\n\n", 1)[1].strip().split("\n")[0],
                             "none", heading)
        self.assertIn("on this machine", out)
        self.assertEqual(self.digest(), {"workstream": "alpha", "gotchas": [], "blocked": [],
                                         "decisions": [], "refusals": [], "briefs": []})

    def test_c5_json_gives_the_same_entries_as_the_text(self) -> None:
        self.arrange(self.t("T1"), self.t("T2", 20))
        one, two = self.claim("T1", "T2")
        self.finish(one, "T1", evidence=evidence_text("T1", gotchas="Watch the cache."))
        self.finish(two, "T2", run_verify=False)
        self.ws("settle", "T1", "T2")
        found = self.digest()
        out = self.ok("retro", "-w", "alpha")
        self.assertEqual(len(found["gotchas"]), 1)
        self.assertEqual(len(found["refusals"]), 1)
        for source, heading in retro.HEADINGS.items():
            section = self.section(out, heading)
            listed = [line for line in section.splitlines() if line.startswith("- ")]
            self.assertEqual([line[2:].split(":", 1)[0] for line in listed],
                             [e["task"] for e in found[source]], source)

    def test_it_changes_nothing(self) -> None:
        self.arrange(self.t("T1"))
        head = self.git("rev-parse", "HEAD")
        self.ok("retro", "-w", "alpha")
        self.assertEqual(self.git("rev-parse", "HEAD"), head)
        self.assertEqual(self.git("status", "--porcelain"), "")


def task_with(row: dict, **fields) -> dict:
    return {**row, **fields}
