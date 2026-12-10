"""The read model. health_findings is tested on in-memory fixtures; git_facts and
build_snapshot run against a throwaway repository."""

from __future__ import annotations

import json
import os
import re
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from tests.helpers import WsTestCase, task
from tests.test_schema import load_schema, problems
from workstream import epics, registry, snapshot, tasks
from workstream.config import Config
from workstream.fsutil import sha256
from workstream.project import Project

NOW = datetime(2026, 10, 31, 12, 0, tzinfo=timezone.utc)
CONFIG = Config(integration="trunk")


def full(tid: str, priority: int = 10, status: str = "todo", **extra) -> dict:
    return tasks.normalize_task(task(tid, priority, status=status, **extra), CONFIG)


def clean_inputs() -> tuple[dict, dict, dict]:
    """A registry, queues and git facts that should produce no finding at all."""
    reg = {"workstreams": [{"id": "alpha", "status": "active"}, {"id": "old", "status": "done"}]}
    queues = {
        "alpha": {
            "tasks": [
                full("AL-01", status="done", commit="abc", branch="task/al-one"),
                full("AL-02", 20, status="in-progress", branch="task/al-two",
                     startedAt="2026-10-31T10:00:00Z", claimedBy="worker"),
                full("AL-03", 30, branch="task/al-three"),
            ],
            "evidence": ["AL-01"], "errors": [], "warnings": [],
        },
        # A closed workstream's done tasks are history: never a finding.
        "old": {"tasks": [full("OL-01", status="done", commit="def")], "evidence": [],
                "errors": [], "warnings": []},
    }
    facts = {
        "branch": "trunk",
        "taskBranches": ["task/al-two", "task/al-three"],
        "worktrees": [
            {"path": "/repo", "head": "1", "branch": "trunk", "main": True},
            {"path": "/repo/.wt/two", "head": "2", "branch": "task/al-two", "main": False},
        ],
        "dirtyTracking": [],
    }
    return reg, queues, facts


def kinds(findings: list[dict]) -> list[str]:
    return [f["kind"] for f in findings]


class HealthFindingsTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Project(root=Path(tmp.name).resolve(), config=CONFIG)

    def findings(self, reg, queues, facts, stale_hours: float = 24) -> list[dict]:
        return snapshot.health_findings(self.project, reg, queues, facts, NOW, stale_hours)

    def test_a_clean_fixture_fires_nothing(self) -> None:
        self.assertEqual(self.findings(*clean_inputs()), [])

    def test_invalid_carries_validate_errors_and_warnings_with_their_levels(self) -> None:
        reg, queues, facts = clean_inputs()
        queues["alpha"]["errors"] = ["alpha: AL-02: done without a commit"]
        queues["alpha"]["warnings"] = ["alpha: AL-02 and AL-03 both list 'a'"]
        found = self.findings(reg, queues, facts)
        self.assertEqual([(f["kind"], f["level"], f["workstream"]) for f in found],
                         [("invalid", "error", "alpha"), ("invalid", "warning", "alpha")])
        self.assertEqual(found[0]["message"], "alpha: AL-02: done without a commit")

    def test_stale_claim_fires_past_stale_hours_only(self) -> None:
        reg, queues, facts = clean_inputs()
        self.assertEqual(self.findings(reg, queues, facts, stale_hours=3), [])
        found = self.findings(reg, queues, facts, stale_hours=1)
        self.assertEqual(kinds(found), ["stale-claim"])
        self.assertEqual((found[0]["workstream"], found[0]["task"]), ("alpha", "AL-02"))
        self.assertIn("2h", found[0]["message"])

    def test_unclaim_is_offered_only_when_no_worktree_has_the_branch(self) -> None:
        reg, queues, facts = clean_inputs()
        live = self.findings(reg, queues, facts, stale_hours=0)
        self.assertEqual(kinds(live), ["stale-claim"])
        self.assertEqual(live[0]["actions"], [])
        self.assertIn("a worktree has task/al-two checked out", live[0]["message"])

        facts["worktrees"] = facts["worktrees"][:1]
        gone = self.findings(reg, queues, facts, stale_hours=0)
        self.assertEqual(gone[0]["actions"],
                         [{"action": "unclaim", "workstream": "alpha", "task": "AL-02"}])

    def test_unclaim_is_not_offered_where_act_would_refuse(self) -> None:
        reg, queues, facts = clean_inputs()
        facts["worktrees"] = facts["worktrees"][:1]
        for change in ({"branch": "elsewhere"},
                       {"dirtyTracking": ["workstreams/alpha/tasks_list.json"]},
                       {"dirtyTracking": ["workstreams/workstreams.json"]}):
            found = self.findings(reg, queues, {**facts, **change}, stale_hours=0)
            stale = [f for f in found if f["kind"] == "stale-claim"]
            self.assertEqual(stale[0]["actions"], [], change)

    def test_orphan_branch_fires_for_a_done_task_and_an_unnamed_branch(self) -> None:
        reg, queues, facts = clean_inputs()
        facts["taskBranches"] += ["task/al-one", "task/stray"]
        found = self.findings(reg, queues, facts)
        self.assertEqual(kinds(found), ["orphan-branch", "orphan-branch"])
        self.assertEqual((found[0]["task"], found[0]["message"]),
                         ("AL-01", "branch task/al-one: its task AL-01 is done"))
        self.assertEqual((found[1]["task"], found[1]["message"]),
                         (None, "branch task/stray: no open task names it"))

    def test_orphan_worktree_fires_off_any_in_progress_branch(self) -> None:
        reg, queues, facts = clean_inputs()
        facts["worktrees"] += [
            {"path": "/repo/.wt/three", "head": "3", "branch": "task/al-three", "main": False},
            {"path": "/repo/.wt/detached", "head": "4", "branch": None, "main": False},
        ]
        found = self.findings(reg, queues, facts)
        self.assertEqual(kinds(found), ["orphan-worktree", "orphan-worktree"])
        self.assertIn("/repo/.wt/three on task/al-three", found[0]["message"])
        self.assertIn("a detached HEAD", found[1]["message"])

    def test_missing_evidence_fires_for_a_done_task_in_an_open_workstream(self) -> None:
        reg, queues, facts = clean_inputs()
        queues["alpha"]["evidence"] = []
        found = self.findings(reg, queues, facts)
        self.assertEqual([(f["kind"], f["task"]) for f in found],
                         [("missing-evidence", "AL-01")])

    def test_dirty_tracking_groups_tracking_paths_and_ignores_the_rest(self) -> None:
        reg, queues, facts = clean_inputs()
        facts["dirtyTracking"] = ["workstreams/alpha/PROGRESS.md", "workstreams/tools/x.py",
                                  "workstreams/workstreams.json"]
        found = self.findings(reg, queues, facts)
        self.assertEqual([(f["kind"], f["workstream"]) for f in found],
                         [("dirty-tracking", None), ("dirty-tracking", "alpha")])
        self.assertIn("workstreams/workstreams.json", found[0]["message"])
        self.assertNotIn("tools", found[1]["message"])

    def test_a_workstream_folder_anywhere_owns_its_dirty_paths(self) -> None:
        reg, queues, facts = clean_inputs()
        reg["workstreams"][0]["path"] = "lib/workstreams/alpha"
        facts["dirtyTracking"] = ["lib/workstreams/alpha/PROGRESS.md"]
        found = self.findings(reg, queues, facts)
        self.assertEqual([(f["kind"], f["workstream"]) for f in found],
                         [("dirty-tracking", "alpha")])

    def test_wrong_branch_names_the_configured_integration_branch(self) -> None:
        reg, queues, facts = clean_inputs()
        found = self.findings(reg, queues, {**facts, "branch": "task/al-two"})
        self.assertEqual([(f["kind"], f["level"]) for f in found], [("wrong-branch", "warning")])
        self.assertIn("not trunk", found[0]["message"])

    def test_errors_sort_before_warnings(self) -> None:
        reg, queues, facts = clean_inputs()
        queues["alpha"]["errors"] = ["alpha: broken"]
        found = self.findings(reg, queues, {**facts, "branch": "elsewhere"})
        self.assertEqual([f["level"] for f in found], ["error", "warning"])

    def test_a_git_error_skips_the_git_kinds(self) -> None:
        reg, queues, _ = clean_inputs()
        queues["alpha"]["evidence"] = []
        found = self.findings(reg, queues, {"error": "git: not a repository"}, stale_hours=0)
        self.assertEqual(kinds(found), ["stale-claim", "missing-evidence"])
        self.assertEqual(found[0]["actions"], [])


class RepoTestCase(WsTestCase):
    integration = "trunk"

    def setUp(self) -> None:
        super().setUp()
        self.new_ws("alpha", "AL")
        self.folder = self.ws_dir / "alpha"
        (self.folder / "evidence").mkdir()
        (self.folder / "evidence" / "AL-01.md").write_text("# AL-01 evidence\n")
        self.write_queue([
            task("AL-01", 10, status="done", commit=self.git("rev-parse", "HEAD").strip()),
            task("AL-02", 20, status="in-progress", branch="task/al-two",
                 startedAt="2026-10-01T00:00:00Z"),
            task("AL-03", 30, status="todo", branch="task/al-three"),
        ])
        self.commit_all("alpha: create")


class GitFactsTests(RepoTestCase):
    def facts(self) -> dict:
        return snapshot.git_facts(self.project(), [{"id": "alpha"}])

    def test_finds_task_branches_worktrees_and_dirty_tracking_paths(self) -> None:
        self.git("branch", "task/al-three")
        worktree = self.root.parent / "wt-two"
        self.git("worktree", "add", "-q", "-b", "task/al-two", str(worktree))
        (self.folder / "PROGRESS.md").write_text("# edited\n")
        (self.root / "unrelated.txt").write_text("not tracking\n")
        facts = self.facts()
        self.assertEqual(facts["branch"], "trunk")
        self.assertEqual(facts["taskBranches"], ["task/al-three", "task/al-two"])
        self.assertEqual(
            [(Path(w["path"]).resolve(), w["branch"], w["main"]) for w in facts["worktrees"]],
            [(self.root, "trunk", True), (worktree.resolve(), "task/al-two", False)],
        )
        self.assertEqual(facts["dirtyTracking"], ["workstreams/alpha/PROGRESS.md"])

    def test_c4_a_commit_on_integration_touching_epics_is_in_the_tracking_paths(self) -> None:
        (self.root / "epics" / "core").mkdir(parents=True)
        (self.root / "epics" / "core" / "login.md").write_text("# Login\n")
        (self.root / "app.py").write_text("print()\n")
        self.commit_all("a spec and some code")
        self.assertEqual(self.git("rev-parse", "--abbrev-ref", "HEAD").strip(), "trunk")
        paths = snapshot.tracking_paths(self.project(), [{"id": "alpha"}])
        self.assertIn("epics", paths)
        touched = self.git("diff", "--name-only", "HEAD~1", "HEAD", "--", *paths).split()
        self.assertEqual(touched, ["epics/core/login.md"])

    def test_an_uncommitted_epics_edit_is_dirty_tracking(self) -> None:
        (self.root / "epics").mkdir()
        (self.root / "epics" / "epics.json").write_text("{}\n")
        self.assertEqual(self.facts()["dirtyTracking"], ["epics/"])

    def test_the_configured_epics_folder_is_the_tracking_path(self) -> None:
        self.append_config('[epics]\ndir = "specs/epics"\n')
        paths = snapshot.tracking_paths(self.project(), [{"id": "alpha"}])
        self.assertEqual(paths[-1], "specs/epics")
        self.assertNotIn("epics", paths)

    def test_task_branches_follow_the_configured_pattern(self) -> None:
        self.edit_config('task = "task/{slug}"', 'task = "feature/{slug}"')
        self.git("branch", "task/al-three")
        self.git("branch", "feature/al-four")
        self.assertEqual(self.facts()["taskBranches"], ["feature/al-four"])

    def test_a_git_failure_is_data_not_an_exception(self) -> None:
        outside = self.root.parent / "not-a-repo"
        outside.mkdir()
        project = Project(root=outside, config=CONFIG)
        with mock.patch.dict(os.environ, {"GIT_CEILING_DIRECTORIES": str(self.root.parent)}):
            facts = snapshot.git_facts(project, [])
        self.assertEqual(list(facts), ["error"])
        self.assertIn("rev-parse", facts["error"])
        missing = Project(root=self.root / "missing", config=CONFIG)
        self.assertEqual(list(snapshot.git_facts(missing, [])), ["error"])

    def test_parse_worktrees_marks_the_first_main_and_a_detached_head(self) -> None:
        porcelain = ("worktree /a\nHEAD 1\nbranch refs/heads/trunk\n\n"
                     "worktree /b\nHEAD 2\ndetached\n")
        self.assertEqual(snapshot.parse_worktrees(porcelain), [
            {"path": "/a", "head": "1", "branch": "trunk", "main": True},
            {"path": "/b", "head": "2", "branch": None, "main": False},
        ])


class WhatAUICantWorkOutTests(RepoTestCase):
    def snap(self, *argv: str) -> dict:
        return json.loads(self.ok("snapshot", *argv))

    def test_the_registry_and_epics_index_are_always_watched(self) -> None:
        self.assertEqual(self.snap()["watch"],
                         [str(self.registry), str(self.root / "epics" / "epics.json")])

    def test_a_workstream_adds_its_queue_and_narrative(self) -> None:
        watch = self.snap("-w", "alpha")["watch"]
        folder = self.ws_dir / "alpha"
        self.assertEqual(watch, [str(self.registry), str(self.root / "epics" / "epics.json"),
                                 str(folder / "tasks_list.json"),
                                 str(folder / "session_handoff.md"), str(folder / "PROGRESS.md")])

    def test_a_verify_key_comes_with_its_command(self) -> None:
        self.set_commands(check="run-the-checks")
        self.write_queue([task("AL-01", 10, status="todo", verify=["check", "echo raw"],
                               acceptance=["x", {"text": "y", "kind": "manual"}])])
        found = self.snap("-w", "alpha")["tasks"][0]
        self.assertEqual(found["verifyCommands"], [{"label": "check", "command": "run-the-checks"},
                                                   {"label": "echo raw", "command": "echo raw"}])
        self.assertEqual(found["acceptanceText"], ["x", "y (manual)"])


class BuildSnapshotTests(RepoTestCase):
    def build(self, ws_id: str | None = None, **kwargs) -> dict:
        return snapshot.build_snapshot(self.project(), ws_id, now=NOW, **kwargs)

    def test_the_read_model_round_trips_through_json(self) -> None:
        data = self.build("alpha")
        self.assertEqual(json.loads(json.dumps(data)), data)
        self.assertEqual(data["snapshotVersion"], 1)
        self.assertEqual(data["repoRoot"], str(self.root))
        self.assertEqual(data["integrationBranch"], "trunk")
        self.assertEqual([t["id"] for t in data["tasks"]], ["AL-01", "AL-02", "AL-03"])
        self.assertEqual((data["wave"]["state"], data["wave"]["ids"]), ("ready", ["AL-03"]))
        self.assertEqual(data["wave"]["leftovers"], ["AL-02"])
        self.assertEqual(data["git"]["branch"], "trunk")

    def test_revisions_are_sha256_of_the_bytes_on_disk(self) -> None:
        data = self.build()
        self.assertEqual(data["revisions"], {
            "registry": sha256(self.registry.read_bytes()),
            "tasks": {"alpha": sha256((self.folder / "tasks_list.json").read_bytes())},
            "epics": "",
        })
        self.assertNotIn("tasks", data)

    def test_registry_rows_carry_live_progress(self) -> None:
        row = self.build()["registry"][0]
        self.assertEqual(row["progress"], {"total": 3, "todo": 1, "in-progress": 1,
                                           "blocked": 0, "done": 1, "deferred": 0})
        self.assertTrue(row["progressStale"])

    def test_paths_name_only_files_that_exist(self) -> None:
        (self.folder / "PROGRESS.md").unlink()
        paths = self.build("alpha")["paths"]
        self.assertEqual(paths["plan"], str(self.folder / "PLAN.md"))
        self.assertNotIn("progress", paths)
        self.assertEqual(paths["evidence"], {"AL-01": str(self.folder / "evidence" / "AL-01.md")})

    def test_paths_name_the_tasks_file_and_pass_the_schema(self) -> None:
        data = self.build("alpha")
        self.assertEqual(data["paths"]["tasks"], str(self.folder / "tasks_list.json"))
        schema = load_schema("snapshot")
        self.assertEqual(problems(data, schema, schema), [])

    def test_paths_leave_out_a_tasks_file_that_does_not_exist(self) -> None:
        (self.folder / "tasks_list.json").unlink()
        data = self.build("alpha", stale_hours=10_000)
        self.assertNotIn("tasks", data["paths"])
        schema = load_schema("snapshot")
        self.assertEqual(problems(data, schema, schema), [])

    def test_health_sees_the_stale_claim_and_offers_unclaim(self) -> None:
        self.assertEqual([(f["kind"], f["task"], f["actions"]) for f in self.build()["health"]], [(
            "stale-claim", "AL-02",
            [{"action": "unclaim", "workstream": "alpha", "task": "AL-02"}],
        )])

    def test_validate_problems_become_findings_without_missing_files_noise(self) -> None:
        data = self.queue()
        data["tasks"][2]["files"] = ["src/not-yet.rs"]
        data["tasks"][2]["docs"] = ["docs/missing.md"]
        (self.folder / "tasks_list.json").write_text(json.dumps(data))
        self.git("commit", "-q", "-am", "alpha: break AL-03")
        health = self.build(stale_hours=10_000)["health"]
        self.assertEqual([(f["kind"], f["level"], f["message"]) for f in health], [(
            "invalid", "error", "alpha: AL-03: docs path 'docs/missing.md' does not exist",
        )])

    def test_a_broken_queue_is_a_finding_and_the_rest_still_draws(self) -> None:
        self.new_ws("beta", "BE")
        (self.ws_dir / "beta" / "tasks_list.json").write_text("{broken")
        data = self.build(stale_hours=10_000)
        self.assertIn("not valid JSON", " ".join(f["message"] for f in data["health"]))
        self.assertEqual([r["id"] for r in data["registry"]], ["alpha", "beta"])

    def test_a_malformed_task_is_a_finding_and_the_others_still_draw(self) -> None:
        self.write_queue([task("AL-01", 10, status="todo"),
                          {"title": "no id", "phase": 1, "priority": 20, "status": "todo"}])
        data = self.build("alpha", stale_hours=10_000)
        self.assertEqual([t["id"] for t in data["tasks"]], ["AL-01"])
        self.assertIn("task #2: missing id", " ".join(f["message"] for f in data["health"]))

    def test_a_purged_workstream_keeps_its_recorded_progress(self) -> None:
        self.write_queue([task("AL-01", 10, status="done", commit="abc")])
        self.ok("close", "-w", "alpha", "--purge", "--yes")
        self.commit_all("close")
        row = self.build()["registry"][0]
        self.assertEqual(row["progress"]["done"], 1)
        self.assertFalse(row["progressStale"])

    def test_an_unknown_id_is_refused(self) -> None:
        self.assertIn("no workstream with id 'nope'", self.fails("snapshot", "-w", "nope"))

    def test_the_cli_prints_the_snapshot_as_json(self) -> None:
        data = json.loads(self.ok("snapshot", "-w", "alpha", "--stale-hours", "100000"))
        self.assertEqual((data["snapshotVersion"], data["wave"]["ids"]), (1, ["AL-03"]))
        self.assertEqual(data["health"], [])

    def test_held_back_tasks_reach_the_snapshot_and_pass_its_schema(self) -> None:
        self.write_queue([task("AL-01", 10, status="in-progress", branch="task/al-one",
                               startedAt="2026-10-01T00:00:00Z", files=["a.py"]),
                          task("AL-02", 20, status="todo", files=["a.py"]),
                          task("AL-03", 30, status="todo")])
        data = json.loads(self.ok("snapshot", "-w", "alpha", "--stale-hours", "100000"))
        self.assertEqual(data["wave"]["heldBack"], [{"id": "AL-02", "by": "AL-01", "path": "a.py"}])
        self.assertEqual(data["wave"]["ids"], ["AL-03"])
        schema = load_schema("snapshot")
        self.assertEqual(problems(data, schema, schema), [])
        self.assertIn("heldBack", schema["properties"]["wave"]["required"])


class EpicsInTheSnapshotTests(WsTestCase):
    """EP-05: the epics tree, with shown status and links, and revisions.epics."""

    def snap(self) -> dict:
        return json.loads(self.ok("snapshot", "--stale-hours", "100000"))

    def assert_valid(self, data: dict) -> None:
        schema = load_schema("snapshot")
        self.assertEqual(problems(data, schema, schema), [])

    def set_row(self, ws_id: str, **fields) -> None:
        data = registry.load(self.project())
        next(w for w in data["workstreams"] if w["id"] == ws_id).update(fields)
        registry.save(self.project(), data)

    def core_login(self) -> None:
        self.ok("epic", "new", "core", "--title", "Core", "--summary", "s")
        self.ok("epic", "new", "core/login", "--title", "Login", "--summary", "s")

    def test_c1_a_feature_with_an_active_linked_workstream_shows_active_with_its_id(self) -> None:
        self.core_login()
        self.new_ws("w1", None, "--feature", "core/login")
        self.new_ws("w2")
        self.set_row("w1", status="active")
        data = self.snap()
        self.assertEqual(data["snapshotVersion"], 1)
        self.assertEqual(len(data["epics"]), 1)
        epic = data["epics"][0]
        self.assertEqual((epic["id"], epic["status"], epic["storedStatus"], epic["workstreams"]),
                         ("core", "active", "proposed", ["w1"]))
        self.assertEqual(len(epic["features"]), 1)
        login = epic["features"][0]
        self.assertEqual((login["ref"], login["status"], login["storedStatus"]),
                         ("core/login", "active", "proposed"))
        self.assertEqual(login["workstreams"], ["w1"])
        self.assertEqual((login["title"], epic["title"]), ("Login", "Core"))
        self.assert_valid(data)

    def test_c1_the_shown_status_is_epics_derived_and_a_closed_link_is_still_listed(self) -> None:
        self.core_login()
        self.new_ws("w1", None, "--feature", "core/login")
        self.set_row("w1", status="done")
        login = self.snap()["epics"][0]["features"][0]
        self.assertEqual((login["status"], login["workstreams"]), ("proposed", ["w1"]))
        index = epics.load(self.project())
        rows = registry.load(self.project())["workstreams"]
        self.assertEqual(login["status"], epics.derived(index, rows)["core/login"])

    def test_c2_ws_epic_status_changes_revisions_epics_and_nothing_else(self) -> None:
        self.core_login()
        self.new_ws("w1", None, "--feature", "core/login")
        before = self.snap()
        self.assertEqual(before["revisions"]["epics"],
                         sha256((self.root / "epics" / "epics.json").read_bytes()))
        self.ok("epic", "status", "core/login", "planned")
        after = self.snap()
        self.assertEqual(after["revisions"]["epics"],
                         sha256((self.root / "epics" / "epics.json").read_bytes()))
        self.assertNotEqual(after["revisions"]["epics"], before["revisions"]["epics"])
        self.assertEqual(set(after["revisions"]), {"registry", "tasks", "epics"})
        for key in ("registry", "tasks"):
            self.assertEqual(after["revisions"][key], before["revisions"][key], key)
        self.assertEqual(after["epics"][0]["features"][0]["storedStatus"], "planned")

    def test_c3_no_epics_folder_means_no_epics_and_an_empty_revision(self) -> None:
        self.new_ws("w1")
        self.assertFalse((self.root / "epics").exists())
        data = self.snap()
        self.assertEqual(data["epics"], [])
        self.assertEqual(data["revisions"]["epics"], "")
        self.assertEqual(data["snapshotVersion"], 1)
        self.assert_valid(data)

    def test_the_configured_epics_folder_is_the_one_read(self) -> None:
        self.append_config('[epics]\ndir = "specs/epics"\n')
        self.core_login()
        data = self.snap()
        self.assertEqual([e["id"] for e in data["epics"]], ["core"])
        self.assertEqual(data["revisions"]["epics"],
                         sha256((self.root / "specs" / "epics" / "epics.json").read_bytes()))

    def test_an_unreadable_index_is_a_finding_and_the_rest_still_draws(self) -> None:
        self.new_ws("w1")
        (self.root / "epics").mkdir()
        (self.root / "epics" / "epics.json").write_text("{broken")
        data = self.snap()
        self.assertEqual(data["epics"], [])
        self.assertEqual(data["revisions"]["epics"], sha256(b"{broken"))
        self.assertEqual([r["id"] for r in data["registry"]], ["w1"])
        self.assertIn(("invalid", "error", None),
                      [(f["kind"], f["level"], f["workstream"]) for f in data["health"]])
        self.assertIn("not valid JSON", " ".join(f["message"] for f in data["health"]))
        self.assert_valid(data)


class EpicsWatchedAndIdRuleTests(WsTestCase):
    """EF-01: the epics index and folder among what to watch, and the id rule."""

    def snap(self) -> dict:
        return json.loads(self.ok("snapshot", "--stale-hours", "100000"))

    def assert_valid(self, data: dict) -> None:
        schema = load_schema("snapshot")
        self.assertEqual(problems(data, schema, schema), [])

    def assert_epics_watched(self, data: dict) -> None:
        index = self.root / "epics" / "epics.json"
        self.assertEqual(data["watch"][:2], [str(self.registry), str(index)])
        self.assertEqual(data["refresh"][:2], [
            {"path": str(self.registry), "recursive": False},
            {"path": str(self.root / "epics"), "recursive": True}])

    def test_c1_an_index_is_watched_after_the_registry_and_its_folder_refreshes(self) -> None:
        self.ok("epic", "new", "core", "--title", "Core", "--summary", "s")
        self.assertTrue((self.root / "epics" / "epics.json").exists())
        data = self.snap()
        self.assert_epics_watched(data)
        self.assertEqual(len(data["watch"]), 2)
        self.assert_valid(data)

    def test_c2_no_epics_folder_still_names_both_and_builds(self) -> None:
        self.assertFalse((self.root / "epics").exists())
        data = self.snap()
        self.assert_epics_watched(data)
        self.assertEqual(data["epics"], [])
        self.assert_valid(data)

    def test_c2_the_folder_follows_the_config(self) -> None:
        self.append_config('[epics]\ndir = "specs/epics"\n')
        data = self.snap()
        self.assertIn(str(self.root / "specs" / "epics" / "epics.json"), data["watch"])
        self.assertIn({"path": str(self.root / "specs" / "epics"), "recursive": True},
                      data["refresh"])

    def test_c4_any_snapshot_carries_the_id_rule_and_passes_its_schema(self) -> None:
        self.new_ws("alpha")
        for argv in ((), ("-w", "alpha")):
            data = json.loads(self.ok("snapshot", *argv))
            self.assertEqual(data["idRule"], {
                "pattern": "^[a-z][a-z0-9_-]*$",
                "text": "ids are lower-case letters, digits, - or _, starting with a letter"})
            self.assert_valid(data)
        self.assertEqual(data["snapshotVersion"], 1)
        self.assertEqual(data["idRule"]["pattern"], registry.ID_RE.pattern)

    def test_c4_the_schema_checks_the_id_rule_shape(self) -> None:
        schema = load_schema("snapshot")
        for bad in ({"pattern": "^x$"}, {"pattern": "^x$", "text": "t", "extra": "x"},
                    {"pattern": 1, "text": "t"}):
            with self.subTest(bad=bad):
                data = self.snap()
                data["idRule"] = bad
                self.assertNotEqual(problems(data, schema, schema), [])


class EpicOffersInTheSnapshotTests(WsTestCase):
    """EV-01: each epic and feature row says its spec, the statuses and links it offers, and
    for a feature who implemented it."""

    snap = EpicsInTheSnapshotTests.snap
    assert_valid = EpicsInTheSnapshotTests.assert_valid
    set_row = EpicsInTheSnapshotTests.set_row
    core_login = EpicsInTheSnapshotTests.core_login

    def row(self, data: dict, ref: str) -> dict:
        epic_id, _, feature_id = ref.partition("/")
        epic = next(e for e in data["epics"] if e["id"] == epic_id)
        return next(f for f in epic["features"] if f["id"] == feature_id) if feature_id else epic

    def test_ev01_c1_a_proposed_unlinked_feature_offers_planned_dropped_and_every_link(
            self) -> None:
        self.core_login()
        self.new_ws("w1")
        self.new_ws("w2", None, "--epic", "core")
        self.set_row("w2", status="done")
        data = self.snap()
        login = self.row(data, "core/login")
        self.assertEqual(login["storedStatus"], "proposed")
        self.assertEqual(login["workstreams"], [])
        self.assertEqual(login["statusChoices"], ["planned", "dropped"])
        self.assertEqual(login["linkable"], ["w1", "w2"])
        self.assertEqual(login["unlinkable"], [])
        self.assertEqual(login["spec"], "epics/core/login.md")
        self.assertEqual(login["implementedBy"], [])
        self.assertTrue((self.root / login["spec"]).is_file())
        self.assertEqual(data["snapshotVersion"], 1)
        self.assert_valid(data)

    def test_ev01_c2_a_feature_closed_as_done_offers_no_status_and_names_its_implementer(
            self) -> None:
        self.core_login()
        self.new_ws("w1", None, "--feature", "core/login")
        self.new_ws("w2")
        self.set_row("w1", status="done",
                     closed={"commit": "abc1234def", "pruned": False,
                             "features": {"done": ["core/login"]}})
        epics.mark_done(self.project(), ["core/login"])
        data = self.snap()
        login = self.row(data, "core/login")
        self.assertEqual(login["storedStatus"], "done")
        self.assertEqual(login["statusChoices"], [])
        self.assertEqual(login["implementedBy"], [{"workstream": "w1", "commit": "abc1234def"}])
        self.assertEqual(login["linkable"], ["w2"])
        self.assertEqual(login["unlinkable"], ["w1"])
        self.assert_valid(data)

    def test_ev01_c3_an_epic_offers_done_only_with_no_features_and_no_open_link(self) -> None:
        self.core_login()
        self.ok("epic", "new", "solo", "--title", "Solo", "--summary", "s")
        self.ok("epic", "new", "busy", "--title", "Busy", "--summary", "s")
        self.new_ws("w1", None, "--epic", "busy")
        self.set_row("w1", status="active")
        data = self.snap()
        core, solo, busy = (self.row(data, r) for r in ("core", "solo", "busy"))
        self.assertEqual(core["statusChoices"], ["planned", "dropped"])
        self.assertEqual(core["spec"], "epics/core/EPIC.md")
        self.assertEqual(solo["statusChoices"], ["planned", "done", "dropped"])
        self.assertEqual(solo["spec"], "epics/solo/EPIC.md")
        self.assertTrue((self.root / solo["spec"]).is_file())
        self.assertNotIn("done", busy["statusChoices"])
        self.assertNotIn("implementedBy", core)
        self.assert_valid(data)

    def test_ev01_c4_under_required_a_rows_last_epic_is_not_unlinkable(self) -> None:
        self.append_config("[epics]\nrequired = true")
        self.core_login()
        self.ok("epic", "new", "docs", "--title", "Docs", "--summary", "s")
        self.new_ws("w1", None, "--epic", "core")
        self.new_ws("w2", None, "--epic", "core", "--epic", "docs")
        self.new_ws("w3", None, "--feature", "core/login")
        data = self.snap()
        core, login = self.row(data, "core"), self.row(data, "core/login")
        self.assertEqual(core["workstreams"], ["w1", "w2", "w3"])
        self.assertEqual(core["unlinkable"], ["w2"])
        self.assertEqual(core["linkable"], [])
        self.assertEqual(self.row(data, "docs")["unlinkable"], ["w2"])
        # Unlinking a feature leaves the epic, so it is always offered.
        self.assertEqual(login["unlinkable"], ["w3"])
        self.assert_valid(data)

    def test_ev01_without_required_every_linked_row_is_unlinkable(self) -> None:
        self.core_login()
        self.new_ws("w1", None, "--epic", "core")
        self.assertEqual(self.row(self.snap(), "core")["unlinkable"], ["w1"])


class DetailFactsTests(RepoTestCase):
    """What a detail view shows that the IDE must not work out: graph facts, scope, baseline."""

    def build(self) -> dict:
        return snapshot.build_snapshot(self.project(), "alpha", now=NOW, stale_hours=10_000)

    def assert_schema(self, data: dict) -> None:
        schema = load_schema("snapshot")
        self.assertEqual(problems(data, schema, schema), [])

    def test_a_three_task_chain_gives_unblocks_and_waiting_on(self) -> None:
        self.write_queue([task("AL-01", 10, status="done", commit="abc"),
                          task("AL-02", 20, status="todo", blockedBy=["AL-01"]),
                          task("AL-03", 30, status="todo", blockedBy=["AL-02"])])
        data = self.build()
        facts = {t["id"]: (t["unblocks"], t["waitingOn"]) for t in data["tasks"]}
        self.assertEqual(facts, {"AL-01": (["AL-02"], []),
                                 "AL-02": (["AL-03"], []),
                                 "AL-03": ([], ["AL-02"])})
        self.assert_schema(data)

    def test_a_task_lists_every_dependent_and_every_unfinished_blocker(self) -> None:
        self.write_queue([task("AL-01", 10, status="todo"),
                          task("AL-02", 20, status="todo", blockedBy=["AL-01"]),
                          task("AL-03", 30, status="todo", blockedBy=["AL-01", "AL-02"])])
        facts = {t["id"]: (t["unblocks"], t["waitingOn"]) for t in self.build()["tasks"]}
        self.assertEqual(facts["AL-01"], (["AL-02", "AL-03"], []))
        self.assertEqual(facts["AL-03"], ([], ["AL-01", "AL-02"]))

    def test_scope_and_baseline_for_one_workstream(self) -> None:
        path = self.folder / "tasks_list.json"
        data = json.loads(path.read_text())
        data["scope"] = {"inScope": ["src/"], "outOfScope": ["ui/"], "rule": "reads only"}
        tasks.save(path, data)
        (self.root / ".workstream").mkdir(exist_ok=True)
        (self.root / ".workstream" / "baseline.json").write_text(json.dumps({
            "schemaVersion": 1, "commit": "c0", "recordedAt": "2026-10-01T00:00:00Z",
            "keys": {"lint": {"parser": "regex", "command": "ruff", "exit": 1,
                              "findings": ["a", "b"]},
                     "test": {"parser": "exit-code", "command": "make test", "exit": 0,
                              "findings": []}}}))
        (self.folder / "baseline.json").write_text(json.dumps({
            "schemaVersion": 1, "commit": "c1", "recordedAt": "2026-10-20T00:00:00Z",
            "keys": {"test": {"parser": "exit-code", "command": "make test", "exit": 2,
                              "findings": []}}}))
        snap = self.build()
        self.assertEqual(snap["scope"], {"inScope": ["src/"], "outOfScope": ["ui/"],
                                         "rule": "reads only"})
        self.assertEqual(snap["baseline"], {"keys": [
            {"key": "lint", "source": "project", "parser": "regex", "command": "ruff",
             "exit": 1, "findings": 2, "recordedAt": "2026-10-01T00:00:00Z", "commit": "c0"},
            {"key": "test", "source": "workstream", "parser": "exit-code",
             "command": "make test", "exit": 2, "findings": 0,
             "recordedAt": "2026-10-20T00:00:00Z", "commit": "c1"},
        ], "errors": []})
        self.assert_schema(snap)

    def test_no_scope_and_no_baseline_are_null_and_empty(self) -> None:
        snap = self.build()
        self.assertIsNone(snap["scope"])
        self.assertEqual(snap["baseline"], {"keys": [], "errors": []})
        self.assert_schema(snap)

    def test_a_broken_baseline_is_named_and_the_other_still_draws(self) -> None:
        (self.folder / "baseline.json").write_text("{broken")
        (self.root / ".workstream").mkdir(exist_ok=True)
        (self.root / ".workstream" / "baseline.json").write_text(json.dumps(
            {"recordedAt": "2026-10-01T00:00:00Z", "keys": {"lint": {"findings": ["x"]}}}))
        found = self.build()["baseline"]
        self.assertEqual([(k["key"], k["findings"], k["exit"]) for k in found["keys"]],
                         [("lint", 1, None)])
        self.assertEqual(len(found["errors"]), 1)
        self.assertIn("not valid JSON", found["errors"][0])

    def test_the_snapshot_without_w_has_none_of_them(self) -> None:
        snap = snapshot.build_snapshot(self.project(), now=NOW)
        self.assertNotIn("scope", snap)
        self.assertNotIn("baseline", snap)


class RowActionsTests(RepoTestCase):
    def build(self) -> dict:
        return snapshot.build_snapshot(self.project(), now=NOW)

    def set_status(self, status: str, sync: bool = True) -> None:
        if sync:
            self.ok("sync")
        data = json.loads(self.registry.read_text())
        data["workstreams"][0]["status"] = status
        self.registry.write_text(json.dumps(data, indent=2) + "\n")

    def test_each_status_offers_what_act_would_accept(self) -> None:
        for status, expected in (("active", ["pause"]), ("paused", ["resume"]), ("done", []),
                                 ("planned", ["pause"]), ("abandoned", [])):
            with self.subTest(status=status):
                self.set_status(status)
                row = self.build()["registry"][0]
                self.assertFalse(row["progressStale"])
                self.assertEqual(row["actions"], expected)

    def test_a_progress_stale_row_offers_sync(self) -> None:
        self.set_status("active", sync=False)
        row = self.build()["registry"][0]
        self.assertTrue(row["progressStale"])
        self.assertEqual(row["actions"], ["pause", "sync"])
        self.assertIn("sync", row["actions"])

    def test_the_actions_come_from_the_one_table(self) -> None:
        self.set_status("active")
        with mock.patch.dict(snapshot.ACTION_STATUSES, {"pause": ("paused",)}):
            self.assertEqual(self.build()["registry"][0]["actions"], [])


LOGIC_JS = Path(__file__).resolve().parent.parent / "src/workstream/assets/web/logic.js"


def prompt_text_strings() -> dict[str, str]:
    """promptText's strings from logic.js, by kind, with `${ws}` written as `{ws}`. The last
    return, which has no `if`, is abandon's."""
    body = LOGIC_JS.read_text().split("export function promptText(kind, ws) {", 1)[1]
    body = body.split("\n}", 1)[0]
    found = dict(re.findall(r"if \(kind === '(\w+)'\) return `([^`]*)`", body))
    found["abandon"] = re.findall(r"\n  return `([^`]*)`", body)[-1]
    return {k: v.replace("${ws}", "{ws}") for k, v in found.items()}


class RowLaunchesTests(RepoTestCase):
    build = RowActionsTests.build
    set_status = RowActionsTests.set_status

    def test_each_open_status_offers_the_four_launches_in_order(self) -> None:
        for status in ("active", "paused", "planned"):
            with self.subTest(status=status):
                self.set_status(status)
                launches = self.build()["registry"][0]["launches"]
                self.assertEqual([l["kind"] for l in launches],
                                 ["run", "coordinate", "close", "abandon"])
                self.assertEqual(launches[0]["prompt"],
                                 "Use the ws-run skill to run workstream alpha.")

    def test_a_closed_row_offers_none(self) -> None:
        for status in ("done", "abandoned"):
            with self.subTest(status=status):
                self.set_status(status)
                self.assertEqual(self.build()["registry"][0]["launches"], [])

    def test_only_abandon_asks_for_a_reason(self) -> None:
        self.set_status("active")
        launches = {l["kind"]: l for l in self.build()["registry"][0]["launches"]}
        self.assertEqual(launches["abandon"]["ask"], "reason")
        self.assertTrue(launches["abandon"]["prompt"].endswith(": "))
        self.assertEqual(launches["abandon"]["prompt"],
                         "Use the ws-coordinate skill to abandon workstream alpha: ")
        self.assertEqual([k for k, l in launches.items() if "ask" in l], ["abandon"])

    def test_the_prompts_match_promptText_in_logic_js(self) -> None:
        web = prompt_text_strings()
        self.assertEqual(set(web), set(snapshot.ROW_LAUNCHES))
        for kind in ("run", "coordinate", "close"):
            self.assertEqual(snapshot.LAUNCH_PROMPTS[kind], web[kind], kind)
        # The web copy ends in a placeholder for the reason; the snapshot's stops before it.
        self.assertEqual(web["abandon"], snapshot.LAUNCH_PROMPTS["abandon"] + "<why>")


class RefreshTests(RepoTestCase):
    def test_refresh_holds_the_registry_each_folder_and_gits_files(self) -> None:
        self.new_ws("beta", "BE")
        git_dir = Path(self.git("rev-parse", "--absolute-git-dir").strip())
        refresh = snapshot.build_snapshot(self.project(), now=NOW)["refresh"]
        self.assertEqual(refresh, [
            {"path": str(self.registry), "recursive": False},
            {"path": str(self.root / "epics"), "recursive": True},
            {"path": str(self.ws_dir / "alpha"), "recursive": True},
            {"path": str(self.ws_dir / "beta"), "recursive": True},
            {"path": str(git_dir / "HEAD"), "recursive": False},
            {"path": str(git_dir / "index"), "recursive": False},
            {"path": str(git_dir / "packed-refs"), "recursive": False},
            {"path": str(git_dir / "refs" / "heads"), "recursive": True},
            {"path": str(git_dir / "worktrees"), "recursive": True},
        ])

    def test_a_linked_checkout_watches_its_own_head_and_the_shared_refs(self) -> None:
        linked = self.root.parent / "linked"
        self.git("worktree", "add", "-q", "-b", "task/linked", str(linked))
        common = Path(self.git("rev-parse", "--absolute-git-dir").strip())
        found = {e["path"]: e["recursive"] for e in snapshot.git_refresh(linked)}
        self.assertEqual(found, {str(common / "worktrees" / "linked" / "HEAD"): False,
                                 str(common / "worktrees" / "linked" / "index"): False,
                                 str(common / "packed-refs"): False,
                                 str(common / "refs" / "heads"): True,
                                 str(common / "worktrees"): True})

    def test_outside_a_repository_git_adds_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as bare:
            self.assertEqual(snapshot.git_refresh(Path(bare)), [])

    def test_watch_gains_no_git_paths(self) -> None:
        data = snapshot.build_snapshot(self.project(), now=NOW)
        self.assertEqual(data["watch"], [str(self.registry), str(self.root / "epics" / "epics.json")])

    def test_the_snapshot_with_both_fields_passes_its_schema(self) -> None:
        schema = load_schema("snapshot")
        for argv in ((), ("-w", "alpha")):
            data = json.loads(self.ok("snapshot", *argv))
            self.assertIn("refresh", data)
            self.assertTrue(all("actions" in row for row in data["registry"]))
            self.assertTrue(all(len(row["launches"]) == 4 for row in data["registry"]))
            self.assertEqual(problems(data, schema, schema), [])
        self.assertIn("refresh", schema["required"])
        self.assertIn("actions", schema["properties"]["registry"]["items"]["required"])


if __name__ == "__main__":
    unittest.main()
