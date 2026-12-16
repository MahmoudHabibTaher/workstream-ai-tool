"""The guarded writer: each action commits exactly the paths it changed; every refusal leaves
every file byte-identical and HEAD where it was; a no-op sync makes no commit; a failing commit
restores the original bytes. Runs on a branch that isn't called main, to prove nothing assumes
one."""

from __future__ import annotations

import json
import os
import subprocess
import unittest
from pathlib import Path
from unittest import mock

from tests.helpers import WsTestCase, task
from workstream import act, fsutil, snapshot, tasks
from workstream.config import Config
from workstream.errors import Refused
from workstream.project import Project

WS_ID = "flow"
REGISTRY_REL = "workstreams/workstreams.json"
TASKS_REL = f"workstreams/{WS_ID}/tasks_list.json"


class ActTestCase(WsTestCase):
    integration = "trunk"

    def setUp(self) -> None:
        super().setUp()
        self.new_ws(WS_ID, "FL")
        self.new_ws("other", "OT")
        self.write_queue([
            task("FL-01", 10, status="in-progress", branch="task/flow-1",
                 startedAt="2026-10-01T00:00:00Z", baseCommit="0000000", claimedBy="worker"),
            task("FL-02", 20, status="todo", branch="task/flow-2"),
        ], WS_ID)
        (self.root / "src").mkdir()
        (self.root / "src" / "base.txt").write_text("base\n")
        self.commit_all("seed")
        # The fixture's stored progress is stale on purpose; sync it once so tests start
        # from a registry a no-op sync leaves alone.
        self.act_ok("sync", "--expect-registry", self.rev("registry"))

    # --- helpers --------------------------------------------------------------------------

    def head(self) -> str:
        return self.git("rev-parse", "HEAD").strip()

    def rev(self, which: str) -> str:
        """What a UI would pass: the snapshot's own revisions."""
        revisions = snapshot.build_snapshot(self.project())["revisions"]
        return revisions["registry"] if which == "registry" else revisions["tasks"][WS_ID]

    def tree_bytes(self) -> dict[str, bytes]:
        return {str(p.relative_to(self.root)): p.read_bytes()
                for p in sorted(self.root.rglob("*")) if p.is_file() and ".git" not in p.parts}

    def act(self, action: str, *extra: str) -> tuple[int, str, str]:
        return self.ws("act", action, "-w", WS_ID, *extra)

    def act_ok(self, action: str, *extra: str) -> str:
        code, out, err = self.act(action, *extra)
        self.assertEqual(code, 0, err)
        return out

    def expect_both(self) -> list[str]:
        return ["--expect-registry", self.rev("registry"), "--expect-tasks", self.rev("tasks")]

    def assert_committed(self, message: str, paths: list[str]) -> None:
        self.assertEqual(self.git("log", "-1", "--format=%s").strip(), message)
        shown = self.git("show", "--name-only", "--format=", "HEAD").split()
        self.assertEqual(sorted(shown), sorted(paths))


class ActionTests(ActTestCase):
    def test_pause_then_resume_each_commit_only_the_registry(self) -> None:
        self.assertIn("committed", self.act_ok("pause", "--notes", "parked", *self.expect_both()))
        self.assert_committed("flow: pause (ws act)", [REGISTRY_REL])
        self.assertEqual((self.entry(WS_ID)["status"], self.entry(WS_ID)["notes"]),
                         ("paused", "parked"))
        self.act_ok("resume", "--expect-registry", self.rev("registry"))
        self.assert_committed("flow: resume (ws act)", [REGISTRY_REL])
        self.assertEqual(self.entry(WS_ID)["status"], "active")
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_unclaim_commits_the_queue_and_the_registry(self) -> None:
        self.act_ok("unclaim", "--task", "FL-01", *self.expect_both())
        self.assert_committed("flow: unclaim FL-01 (ws act)", [REGISTRY_REL, TASKS_REL])
        t = self.by_id("FL-01", WS_ID)
        self.assertEqual({k: t[k] for k in ("status", "startedAt", "claimedBy")},
                         {"status": "todo", "startedAt": None, "claimedBy": None})
        self.assertEqual(self.entry(WS_ID)["progress"]["in-progress"], 0)
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_sync_commits_a_changed_progress(self) -> None:
        self.write_queue([task("OT-01", 10, status="todo")], "other")
        self.git("commit", "-q", "-am", "other: seed")
        self.act_ok("sync", "--expect-registry", self.rev("registry"))
        self.assert_committed("flow: sync (ws act)", [REGISTRY_REL])
        self.assertEqual(self.entry("other")["progress"]["total"], 1)

    def test_a_no_op_sync_makes_no_commit_and_keeps_the_bytes(self) -> None:
        # setUp's sync already ran; the registry's `updated` date would still move.
        data = json.loads(self.registry.read_text())
        data["updated"] = "2000-01-01"
        fsutil.write_json(self.registry, data)
        self.git("commit", "-q", "-am", "backdate")
        before, head = self.tree_bytes(), self.head()
        self.assertEqual(self.act_ok("sync", "--expect-registry", self.rev("registry")),
                         "no change\n")
        self.assertEqual((self.tree_bytes(), self.head()), (before, head))
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_never_commits_or_unstages_anything_but_its_own_paths(self) -> None:
        (self.root / "src" / "base.txt").write_text("staged edit\n")
        self.git("add", "src/base.txt")
        (self.root / "src" / "loose.txt").write_text("untracked\n")
        (self.ws_dir / "README.md").write_text("not a tracking path\n")
        self.act_ok("pause", "--expect-registry", self.rev("registry"))
        self.assert_committed("flow: pause (ws act)", [REGISTRY_REL])
        status = self.git("status", "--porcelain").splitlines()
        self.assertEqual(sorted(status), ["?? src/loose.txt", "?? workstreams/README.md",
                                          "M  src/base.txt"])

    def test_a_dirty_path_in_another_workstream_blocks_only_sync(self) -> None:
        (self.ws_dir / "other" / "PROGRESS.md").write_text("# mid-step\n")
        self.act_ok("pause", "--expect-registry", self.rev("registry"))
        before, head = self.tree_bytes(), self.head()
        code, _, err = self.act("sync", "--expect-registry", self.rev("registry"))
        self.assertEqual((code, self.tree_bytes(), self.head()), (1, before, head))
        self.assertIn("dirty tracking path", err)


class RefusalTests(ActTestCase):
    def test_c1_a_claim_after_an_uncommitted_ws_new_says_to_commit_the_registry(self) -> None:
        self.ok("new", "later", "--title", "L", "--summary", "s", "--tier", "lite")
        self.assertIn(REGISTRY_REL, self.git("status", "--porcelain"))
        head = self.head()
        err = self.fails("claim", "--commit", "FL-02", "-w", WS_ID, "--by", "me")
        self.assertIn("dirty tracking path", err)
        self.assertIn(REGISTRY_REL, err)
        self.assertIn("commit it first", err)
        self.assertIn("ws new", err)
        self.assertEqual(self.head(), head)

    def assert_refused(self, action: str, *extra: str, why: str) -> None:
        before, head = self.tree_bytes(), self.head()
        status = self.git("status", "--porcelain")
        code, out, err = self.act(action, *extra)
        self.assertEqual(code, 1, out)
        self.assertTrue(err.startswith("refused: "), err)
        self.assertIn(why, err)
        self.assertEqual(len(err.strip().splitlines()), 1, err)
        self.assertEqual(self.tree_bytes(), before, "a refusal changed a file")
        self.assertEqual(self.head(), head, "a refusal made a commit")
        self.assertEqual(self.git("status", "--porcelain"), status)

    def test_c3_an_epic_flag_on_pause_is_refused_in_the_old_wording(self) -> None:
        before, head = self.tree_bytes(), self.head()
        code, out, err = self.act("pause", "--ref", "views", *self.expect_both())
        self.assertEqual(code, 1, out)
        self.assertEqual(err.strip(), "refused: --ref applies only to epic actions, not pause")
        self.assertEqual(self.tree_bytes(), before)
        self.assertEqual(self.head(), head)

    def test_refuses_off_the_integration_branch(self) -> None:
        expect = self.expect_both()
        self.git("switch", "-q", "-c", "elsewhere")
        for action, extra in (("pause", []), ("sync", []), ("unclaim", ["--task", "FL-01"])):
            self.assert_refused(action, *extra, *expect, why="not trunk")

    def test_refuses_on_a_dirty_tracking_path(self) -> None:
        for rel in (f"workstreams/{WS_ID}/PROGRESS.md", REGISTRY_REL,
                    f"workstreams/{WS_ID}/evidence/FL-01.md"):
            with self.subTest(rel=rel):
                path = self.root / rel
                path.parent.mkdir(exist_ok=True)
                original = path.read_bytes() if path.exists() else None
                expect = self.expect_both()
                path.write_text(path.read_text() + " " if original is not None else "new\n")
                self.assert_refused("pause", *expect, why="dirty tracking path")
                self.assert_refused("unclaim", "--task", "FL-01", *expect,
                                    why="dirty tracking path")
                if original is None:
                    path.unlink()
                    path.parent.rmdir() if not any(path.parent.iterdir()) else None
                else:
                    path.write_bytes(original)

    def test_refuses_on_a_stale_expect_hash(self) -> None:
        reg, queue_rev = self.rev("registry"), self.rev("tasks")
        stale = "0" * 64
        self.assert_refused("pause", "--expect-registry", stale, why="the registry changed")
        self.assert_refused("unclaim", "--task", "FL-01", "--expect-registry", reg,
                            "--expect-tasks", stale, why="the queue changed")
        # A change committed behind the UI's back makes its drawn hashes stale too.
        self.act_ok("pause", "--expect-registry", reg)
        self.assert_refused("resume", "--expect-registry", reg, why="the registry changed")
        path = self.ws_dir / WS_ID / "tasks_list.json"
        data = tasks.load(path, Config())
        data["tasks"][1]["title"] = "two, retitled"
        tasks.save(path, data)
        self.git("commit", "-q", "-am", "touch queue")
        self.assert_refused("unclaim", "--task", "FL-01", "--expect-registry",
                            self.rev("registry"), "--expect-tasks", queue_rev,
                            why="the queue changed")

    def test_refuses_a_disallowed_transition(self) -> None:
        self.assert_refused("resume", *self.expect_both(), why="resume needs status paused")
        self.act_ok("pause", "--expect-registry", self.rev("registry"))
        self.assert_refused("pause", *self.expect_both(), why="pause needs status planned")
        self.assert_refused("unclaim", "--task", "FL-02", *self.expect_both(),
                            why="unclaim needs an in-progress task")
        self.assert_refused("unclaim", "--task", "FL-09", *self.expect_both(),
                            why="no task FL-09")

    def test_refuses_unclaim_while_a_worktree_has_the_branch(self) -> None:
        worktree = self.root.parent / "wt-one"
        self.git("worktree", "add", "-q", "-b", "task/flow-1", str(worktree))
        self.assert_refused("unclaim", "--task", "FL-01", *self.expect_both(),
                            why="a worktree has task/flow-1 checked out")
        self.git("worktree", "remove", str(worktree))
        self.act_ok("unclaim", "--task", "FL-01", *self.expect_both())

    def test_refuses_misused_arguments(self) -> None:
        expect = self.expect_both()
        self.assert_refused("unclaim", *expect[:2], "--task", "FL-01",
                            why="unclaim needs --expect-tasks")
        self.assert_refused("unclaim", *expect, why="unclaim needs --task")
        self.assert_refused("pause", "--task", "FL-01", *expect, why="only to unclaim")
        self.assert_refused("sync", "--notes", "x", *expect, why="only to pause and resume")
        code, _, err = self.ws("act", "sync", "-w", "nope", "--expect-registry", expect[1])
        self.assertEqual(code, 1)
        self.assertIn("no workstream with id 'nope'", err)
        code, _, err = self.ws("act", "sync", "--expect-registry", expect[1])
        self.assertEqual(code, 1)
        self.assertIn("act needs -w", err)

    def test_refuses_a_broken_queue_without_writing(self) -> None:
        registry_rev = self.rev("registry")
        (self.ws_dir / WS_ID / "tasks_list.json").write_text("{broken")
        self.git("commit", "-q", "-am", "break it")
        self.assert_refused("pause", "--expect-registry", registry_rev, why="not valid JSON")

    def test_refuses_a_broken_registry_without_writing(self) -> None:
        self.registry.write_text("{broken")
        self.git("commit", "-q", "-am", "break it")
        self.assert_refused("pause", "--expect-registry", "x", why="not valid JSON")

    def test_done_and_abandoned_are_not_actions(self) -> None:
        for action in ("done", "abandoned"):
            code, _, err = self.ws("act", action, "-w", WS_ID, "--expect-registry", "x")
            self.assertEqual(code, 2)
            self.assertIn("invalid choice", err)


class ActionTableTests(unittest.TestCase):
    """act refuses exactly the status writes a row's `actions` leave out."""

    def refuses(self, action: str, status: str) -> bool:
        try:
            act.check_transition(action, {"id": "x", "status": status}, None, None, {})
        except Refused:
            return True
        return False

    def test_act_refuses_exactly_what_a_rows_actions_leave_out(self) -> None:
        from workstream import registry
        for status in registry.STATUS_VALUES:
            for stale in (False, True):
                offered = snapshot.row_actions(status, stale)
                for action in ("pause", "resume"):
                    with self.subTest(status=status, action=action, stale=stale):
                        self.assertEqual(self.refuses(action, status), action not in offered)
                # sync is never a refused transition; a row that isn't stale gets `no change`.
                self.assertFalse(self.refuses("sync", status))

    def test_act_reads_the_one_table_in_snapshot(self) -> None:
        self.assertFalse(hasattr(act, "FROM_STATUSES"))
        self.assertEqual(set(act.ACTIONS), set(snapshot.ACTION_STATUSES))
        with mock.patch.dict(snapshot.ACTION_STATUSES, {"pause": ("paused",)}):
            self.assertTrue(self.refuses("pause", "active"))
            self.assertFalse(self.refuses("pause", "paused"))


class ScriptTests(ActTestCase):
    def test_runs_as_a_separate_process(self) -> None:
        # As a UI runs it.
        src = Path(act.__file__).resolve().parent.parent
        env = {**os.environ, "PYTHONPATH": str(src)}
        argv = ["python3", "-B", "-m", "workstream", "act", "pause", "-w", WS_ID,
                "--expect-registry"]
        stale = subprocess.run([*argv, "0" * 64], cwd=self.root, env=env, capture_output=True,
                               text=True)
        self.assertEqual(stale.returncode, 1)
        self.assertTrue(stale.stderr.startswith("refused: stale view"), stale.stderr)
        done = subprocess.run([*argv, self.rev("registry")], cwd=self.root, env=env,
                              capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("committed", done.stdout)
        self.assert_committed("flow: pause (ws act)", [REGISTRY_REL])


class FailedCommitTests(ActTestCase):
    def test_a_failing_commit_restores_the_original_bytes(self) -> None:
        hook = self.root / ".git" / "hooks" / "pre-commit"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/bin/sh\necho 'hook says no' >&2\nexit 1\n")
        hook.chmod(0o755)
        before, head = self.tree_bytes(), self.head()
        code, _, err = self.act("unclaim", "--task", "FL-01", *self.expect_both())
        self.assertEqual(code, 1)
        self.assertIn("refused: commit failed, tracking files restored: hook says no", err)
        self.assertEqual((self.tree_bytes(), self.head()), (before, head))
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_an_error_mid_write_restores_the_original_bytes(self) -> None:
        before = self.tree_bytes()
        with mock.patch.object(act, "commit", side_effect=RuntimeError("boom")), \
                self.assertRaises(RuntimeError):
            act.act(self.project(), "unclaim", WS_ID, task="FL-01",
                    expect_registry=self.rev("registry"), expect_tasks=self.rev("tasks"))
        self.assertEqual(self.tree_bytes(), before)


class DecideCommitTests(ActTestCase):
    LOG_REL = f"workstreams/{WS_ID}/DECISIONS.md"

    def decide(self, *extra: str) -> tuple[int, str, str]:
        return self.ws("decide", "keep it", "--why", "Because. Rejected: no.", "-w", WS_ID, *extra)

    def fails_cleanly(self, needle: str, *extra: str) -> None:
        before, head = self.tree_bytes(), self.head()
        code, _, err = self.decide("--commit", *extra)
        self.assertEqual(code, 1)
        self.assertIn(needle, err)
        self.assertEqual((self.tree_bytes(), self.head()), (before, head))

    def test_one_commit_holding_only_the_log_and_prints_the_hash(self) -> None:
        (self.root / "src" / "base.txt").write_text("someone's edit\n")
        (self.root / "src" / "staged.txt").write_text("staged\n")
        self.git("add", "src/staged.txt")
        head = self.head()
        out = self.ok("decide", "keep it", "--why", "Because. Rejected: no.", "-w", WS_ID,
                      "--commit")
        self.assert_committed(f"{WS_ID}: D001", [self.LOG_REL])
        self.assertEqual(self.git("rev-parse", "HEAD~1").strip(), head)
        short = self.git("rev-parse", "--short", "HEAD").strip()
        self.assertEqual(out.strip(), f"D001; committed {short}")
        self.assertIn("keep it", self.git("show", f"HEAD:{self.LOG_REL}"))
        self.assertEqual(sorted(self.git("status", "--porcelain").splitlines()),
                         [" M src/base.txt", "A  src/staged.txt"])

    def test_it_works_where_there_is_no_log_yet(self) -> None:
        self.ok("new", "small", "--title", "S", "--summary", "s", "--tier", "lite")
        self.commit_all("lite")
        log = self.ws_dir / "small" / "DECISIONS.md"
        self.assertFalse(log.exists())
        out = self.ok("decide", "x", "--why", "y", "--by", "user", "-w", "small", "--commit")
        self.assertIn("D001; committed ", out)
        self.assert_committed("small: D001", ["workstreams/small/DECISIONS.md"])
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_it_refuses_on_another_branch(self) -> None:
        self.git("checkout", "-q", "-b", "task/flow-1")
        self.fails_cleanly("the checkout is on task/flow-1, not trunk")

    def test_it_refuses_with_dirty_tracking_files(self) -> None:
        for path in (self.ws_dir / WS_ID / "PROGRESS.md", self.root / REGISTRY_REL):
            original = path.read_bytes()
            path.write_bytes(original + b"\n")
            with self.subTest(path=path.name):
                self.fails_cleanly("dirty tracking path")
            path.write_bytes(original)

    def test_a_failing_commit_restores_an_existing_log(self) -> None:
        self.fail_commits()
        self.fails_cleanly("commit failed, tracking files restored: hook says no")
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_a_failing_commit_removes_a_new_log_and_unstages_it(self) -> None:
        log = self.ws_dir / WS_ID / "DECISIONS.md"
        log.unlink()
        self.commit_all("no log")
        self.fail_commits()
        self.fails_cleanly("commit failed, tracking files restored: hook says no")
        self.assertFalse(log.exists())
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_without_the_flag_it_writes_and_leaves_the_commit_to_you(self) -> None:
        head = self.head()
        code, out, err = self.decide()
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out.strip(), "D001; commit it")
        self.assertEqual(self.head(), head)
        self.assertEqual(self.git("status", "--porcelain").strip(), f"M {self.LOG_REL}")

    def test_without_the_flag_it_still_writes_on_another_branch(self) -> None:
        self.git("checkout", "-q", "-b", "task/flow-1")
        self.assertEqual(self.decide()[0], 0)
        self.assertIn("keep it", (self.ws_dir / WS_ID / "DECISIONS.md").read_text())

    def hold_on_d002(self) -> None:
        (self.ws_dir / WS_ID / "DECISIONS.md").write_text(
            "# Decisions\n\n---\n\n## D001 (2026-01-01, user): scope\n\nOk. **Closed.**\n\n"
            "## D002 (2026-01-01, plan): which store?\n\nAsked in the plan as Q1. **Open.**\n")
        self.write_queue([
            task("FL-01", 10, status="in-progress", branch="task/flow-1",
                 startedAt="2026-10-01T00:00:00Z", baseCommit="0000000", claimedBy="worker"),
            task("FL-02", 20, status="todo", branch="task/flow-2", needsUserDecision=True,
                 awaits=["D002"]),
        ], WS_ID)
        self.commit_all("hold FL-02")

    def test_closing_with_commit_commits_the_log_and_the_released_queue(self) -> None:
        self.hold_on_d002()
        out = self.ok("decide", "pick", "--why", "Picked.", "--closes", "D002", "-w", WS_ID,
                      "--commit")
        self.assertIn("D003; committed ", out)
        self.assertIn("released: FL-02", out)
        self.assert_committed(f"{WS_ID}: D003", [self.LOG_REL, TASKS_REL])
        self.assertFalse(self.by_id("FL-02", WS_ID)["needsUserDecision"])
        self.assertIn('"needsUserDecision": false', self.git("show", f"HEAD:{TASKS_REL}"))
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_a_failing_closing_commit_restores_the_log_and_the_queue(self) -> None:
        self.hold_on_d002()
        self.fail_commits()
        before, head = self.tree_bytes(), self.head()
        code, _, err = self.ws("decide", "pick", "--why", "Picked.", "--closes", "D002",
                               "-w", WS_ID, "--commit")
        self.assertEqual(code, 1)
        self.assertIn("commit failed, tracking files restored: hook says no", err)
        self.assertEqual((self.tree_bytes(), self.head()), (before, head))
        self.assertTrue(self.by_id("FL-02", WS_ID)["needsUserDecision"])
        self.assertEqual(self.git("status", "--porcelain"), "")

    def fail_commits(self) -> None:
        hook = self.root / ".git" / "hooks" / "pre-commit"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/bin/sh\necho 'hook says no' >&2\nexit 1\n")
        hook.chmod(0o755)


INDEX_REL = "epics/epics.json"


class EpicActTestCase(WsTestCase):
    """The epic writes, on main (WsTestCase's default integration branch)."""

    def head(self) -> str:
        return self.git("rev-parse", "HEAD").strip()

    def revs(self) -> dict:
        return snapshot.build_snapshot(self.project())["revisions"]

    def expect_epics(self) -> list[str]:
        return ["--expect-epics", self.revs()["epics"]]

    def expect_both(self) -> list[str]:
        revisions = self.revs()
        return ["--expect-registry", revisions["registry"], "--expect-epics", revisions["epics"]]

    def tree_bytes(self) -> dict[str, bytes]:
        return {str(p.relative_to(self.root)): p.read_bytes()
                for p in sorted(self.root.rglob("*")) if p.is_file() and ".git" not in p.parts}

    def tree_names(self) -> list[str]:
        return sorted(str(p.relative_to(self.root)) for p in self.root.rglob("*")
                      if ".git" not in p.parts)

    def epic_new(self, ref: str, *expect: str) -> tuple[int, str, str]:
        return self.ws("act", "epic-new", "--ref", ref, "--title", f"{ref} title",
                       "--summary", f"{ref} summary", *expect)

    def new(self, ref: str) -> None:
        self.ok("epic", "new", ref, "--title", f"{ref} title", "--summary", f"{ref} summary")

    def store(self, ref: str, status: str) -> None:
        path = self.root / INDEX_REL
        data = json.loads(path.read_text())
        epic_id, _, feature_id = ref.partition("/")
        epic = next(e for e in data["epics"] if e["id"] == epic_id)
        row = next(f for f in epic["features"] if f["id"] == feature_id) if feature_id else epic
        row["status"] = status
        path.write_text(json.dumps(data, indent=2) + "\n")

    def stored(self, ref: str) -> str:
        data = json.loads((self.root / INDEX_REL).read_text())
        epic_id, _, feature_id = ref.partition("/")
        epic = next(e for e in data["epics"] if e["id"] == epic_id)
        row = next(f for f in epic["features"] if f["id"] == feature_id) if feature_id else epic
        return row["status"]

    def assert_committed(self, message: str, paths: list[str]) -> None:
        self.assertEqual(self.git("log", "-1", "--format=%s").strip(), message)
        shown = self.git("show", "--name-only", "--format=", "HEAD").split()
        self.assertEqual(sorted(shown), sorted(paths))

    def assert_refused(self, argv: list[str], why: str) -> None:
        before, names, head = self.tree_bytes(), self.tree_names(), self.head()
        status = self.git("status", "--porcelain")
        code, out, err = self.ws("act", *argv)
        self.assertEqual(code, 1, out + err)
        self.assertTrue(err.startswith("refused: "), err)
        self.assertIn(why, err)
        self.assertEqual(len(err.strip().splitlines()), 1, err)
        self.assertEqual(self.tree_bytes(), before, "a refusal changed a file")
        self.assertEqual(self.tree_names(), names, "a refusal left a file or folder")
        self.assertEqual(self.head(), head, "a refusal made a commit")
        self.assertEqual(self.git("status", "--porcelain"), status)


class EpicActionTests(EpicActTestCase):
    def test_c1_epic_new_writes_as_ws_epic_new_does_in_one_commit(self) -> None:
        self.new("core")
        self.commit_all("core")
        head = self.head()
        out = self.epic_new("core/login", *self.expect_epics())
        self.assertEqual(out[0], 0, out)
        message = "epic core/login: epic-new (ws act)"
        short = self.git("rev-parse", "--short", "HEAD").strip()
        self.assertEqual(out[1], f"committed {short}: {message}\n")
        self.assert_committed(message, [INDEX_REL, "epics/core/login.md"])
        self.assertEqual(self.git("rev-parse", "HEAD~1").strip(), head)
        self.assertEqual(self.git("status", "--porcelain"), "")
        by_act = self.tree_bytes()
        # The same write through `ws epic new`, from the same start.
        self.git("reset", "-q", "--hard", head)
        self.new("core/login")
        self.assertEqual(self.tree_bytes(), by_act)
        self.assertEqual(self.stored("core/login"), "proposed")

    def test_c2_first_epic_new_in_a_fresh_project_with_an_empty_expect(self) -> None:
        self.assertFalse((self.root / INDEX_REL).exists())
        self.assertEqual(self.revs()["epics"], "")
        self.assertEqual(self.epic_new("core", "--expect-epics", "")[0], 0)
        self.assert_committed("epic core: epic-new (ws act)", [INDEX_REL, "epics/core/EPIC.md"])
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_c2_a_hash_taken_before_another_epic_is_stale(self) -> None:
        self.new("core")
        self.commit_all("core")
        drawn = self.revs()["epics"]
        self.new("other")
        self.commit_all("other")
        for ref in ("core/login", "docs"):
            with self.subTest(ref=ref):
                self.assert_refused(["epic-new", "--ref", ref, "--title", "T", "--summary", "s",
                                     "--expect-epics", drawn], why="stale view: the epics index")
        self.assertFalse((self.root / "epics/core/login.md").exists())
        self.assertFalse((self.root / "epics/docs").exists())
        # An empty expect is stale once an index exists, and a hash is stale without one.
        self.assert_refused(["epic-new", "--ref", "docs", "--title", "T", "--summary", "s",
                             "--expect-epics", ""], why="stale view: the epics index")

    def test_c2_a_failing_first_commit_leaves_no_index_folder_or_staged_file(self) -> None:
        hook = self.root / ".git" / "hooks" / "pre-commit"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/bin/sh\necho 'hook says no' >&2\nexit 1\n")
        hook.chmod(0o755)
        names, head = self.tree_names(), self.head()
        code, _, err = self.epic_new("core", "--expect-epics", "")
        self.assertEqual(code, 1)
        self.assertIn("commit failed, tracking files restored: hook says no", err)
        self.assertEqual((self.tree_names(), self.head()), (names, head))
        self.assertFalse((self.root / "epics").exists())
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_c3_feature_done_is_refused_and_planned_commits_the_index(self) -> None:
        self.new("core")
        self.new("core/login")
        self.commit_all("epics")
        self.assert_refused(["epic-status", "--ref", "core/login", "--status", "done",
                             *self.expect_epics()],
                            why="core/login: only ws close marks a feature done")
        self.assertEqual(self.stored("core/login"), "proposed")
        code, out, err = self.ws("act", "epic-status", "--ref", "core/login", "--status",
                                 "planned", *self.expect_epics())
        self.assertEqual(code, 0, err)
        lines = out.splitlines()
        self.assertTrue(lines[0].startswith("committed "), out)
        self.assertTrue(lines[0].endswith(": epic core/login: epic-status planned (ws act)"))
        # The template spec still has placeholders, so ws epic status's warning follows.
        self.assertEqual(len(lines), 2, out)
        self.assertTrue(lines[1].startswith("warning: epics/core/login.md still has "), out)
        self.assert_committed("epic core/login: epic-status planned (ws act)", [INDEX_REL])
        self.assertEqual(self.stored("core/login"), "planned")
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_c3_the_current_status_is_no_change_without_a_commit(self) -> None:
        self.new("core")
        self.commit_all("core")
        before, head = self.tree_bytes(), self.head()
        out = self.ok("act", "epic-status", "--ref", "core", "--status", "proposed",
                      *self.expect_epics())
        self.assertEqual(out, "no change\n")
        self.assertEqual((self.tree_bytes(), self.head()), (before, head))

    def test_c4_link_commits_the_row_and_required_keeps_the_last_epic(self) -> None:
        self.new("core")
        self.new("core/login")
        self.new_ws("w1")
        self.commit_all("seed")
        self.ok("act", "link", "-w", "w1", "--ref", "core/login", *self.expect_both())
        self.assert_committed("epic core/login: link w1 (ws act)", [REGISTRY_REL])
        self.assertEqual((self.entry("w1")["epics"], self.entry("w1")["features"]),
                         (["core"], ["core/login"]))
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.append_config("[epics]\nrequired = true")
        self.commit_all("required")
        self.assert_refused(["unlink", "-w", "w1", "--ref", "core", *self.expect_both()],
                            why="w1 must keep an epic")
        self.assertEqual(self.entry("w1")["epics"], ["core"])
        # A feature unlink never takes the epic, so it is still allowed.
        self.ok("act", "unlink", "-w", "w1", "--ref", "core/login", *self.expect_both())
        self.assert_committed("epic core/login: unlink w1 (ws act)", [REGISTRY_REL])
        self.assertEqual((self.entry("w1")["epics"], self.entry("w1")["features"]),
                         (["core"], []))

    def test_c5_a_dirty_epics_path_or_a_task_branch_refuses_every_epic_write(self) -> None:
        self.new("core")
        self.new("core/login")
        self.new_ws("w1")
        self.commit_all("seed")
        self.ok("act", "link", "-w", "w1", "--ref", "core", *self.expect_both())
        expect = self.expect_both()
        writes = [["epic-new", "--ref", "docs", "--title", "T", "--summary", "s", *expect[2:]],
                  ["epic-new", "--ref", "core/signup", "--title", "T", "--summary", "s",
                   *expect[2:]],
                  ["epic-status", "--ref", "core/login", "--status", "planned", *expect[2:]],
                  ["link", "-w", "w1", "--ref", "core/login", *expect],
                  ["unlink", "-w", "w1", "--ref", "core", *expect]]
        spec = self.root / "epics/core/EPIC.md"
        original = spec.read_bytes()
        for dirty in ("edit", "untracked", "registry"):
            with self.subTest(dirty=dirty):
                stray = self.root / "epics/core/notes.md"
                if dirty == "edit":
                    spec.write_bytes(original + b"\nhalf-written\n")
                elif dirty == "untracked":
                    stray.write_text("new\n")
                else:
                    self.registry.write_text(self.registry.read_text() + " ")
                for argv in writes:
                    self.assert_refused(argv, why="dirty tracking path")
                spec.write_bytes(original)
                stray.unlink(missing_ok=True)
                self.git("checkout", "-q", "--", REGISTRY_REL)
        self.git("switch", "-q", "-c", "task/w1-1")
        for argv in writes:
            with self.subTest(branch=argv[0]):
                self.assert_refused(argv, why="the checkout is on task/w1-1, not main")

    def test_refuses_misused_arguments(self) -> None:
        self.new("core")
        self.new_ws("w1")
        self.commit_all("seed")
        expect = self.expect_both()
        for argv, why in (
                (["epic-new", "--title", "T", "--summary", "s", *expect[2:]], "needs --ref"),
                (["epic-new", "--ref", "x", "--title", "T", "--summary", "s"],
                 "needs --expect-epics"),
                (["epic-new", "--ref", "x", "--title", "T", *expect[2:]],
                 "needs --title and --summary"),
                (["epic-status", "--ref", "core", *expect[2:]], "needs --status"),
                (["epic-status", "--ref", "core", "--status", "nope", *expect[2:]],
                 "status must be one of"),
                (["epic-status", "--ref", "nope", "--status", "planned", *expect[2:]],
                 "no epic 'nope'"),
                (["link", "--ref", "core", *expect], "link needs -w"),
                (["link", "-w", "w1", "--ref", "core", *expect[2:]],
                 "link needs --expect-registry"),
                (["link", "-w", "nope", "--ref", "core", *expect], "nope"),
                (["epic-new", "-w", "w1", "--ref", "x", "--title", "T", "--summary", "s",
                  *expect[2:]], "-w applies only to link and unlink"),
                (["link", "-w", "w1", "--ref", "core", "--status", "done", *expect],
                 "--status applies only to epic-status"),
                (["link", "-w", "w1", "--ref", "core", "--task", "X-01", *expect],
                 "--task applies only to workstream actions"),
                (["pause", "-w", "w1", "--ref", "core", *expect],
                 "--ref, --expect-epics applies only to epic actions"),
                (["pause", "-w", "w1"], "pause needs --expect-registry"),
                (["epic-status", "--ref", "core", "--status", "planned",
                  "--expect-registry", "0" * 64, *expect[2:]],
                 "stale view: the registry changed")):
            with self.subTest(argv=argv):
                self.assert_refused(argv, why)


class EpicChoicesTests(EpicActTestCase):
    def test_c6_epic_status_accepts_exactly_the_snapshot_status_choices(self) -> None:
        self.new("core")
        for feature, status in (("login", "proposed"), ("signup", "planned"),
                                ("legacy", "dropped"), ("sso", "done")):
            self.new(f"core/{feature}")
            self.store(f"core/{feature}", status)
        self.new("full")
        self.new("full/one")
        self.store("full", "planned")
        for epic, status in (("solo", "proposed"), ("free", "planned"), ("gone", "dropped"),
                             ("fin", "done"), ("busy", "planned")):
            self.new(epic)
            self.store(epic, status)
        self.new_ws("w1", None, "--epic", "busy")
        self.commit_all("seed")
        rows = json.loads(self.ok("snapshot", "--stale-hours", "100000"))["epics"]
        offered = {}
        for epic in rows:
            offered[epic["id"]] = (epic["status"], epic["statusChoices"])
            for f in epic["features"]:
                offered[f["ref"]] = (f["status"], f["statusChoices"])
        self.assertEqual(len(offered), 12)
        expect = self.expect_both()
        head = self.head()
        seen = {True: 0, False: 0}
        from workstream import epics
        for ref, (current, choices) in offered.items():
            current = self.stored(ref)
            for status in epics.STATUS_VALUES:
                if status == current:
                    continue
                with self.subTest(ref=ref, status=status):
                    code, out, err = self.ws("act", "epic-status", "--ref", ref, "--status",
                                             status, *expect)
                    accepted = code == 0
                    self.assertEqual(accepted, status in choices, out + err)
                    seen[accepted] += 1
                    if accepted:
                        self.assertEqual(self.stored(ref), status)
                        self.assertEqual(self.git("rev-parse", "HEAD~1").strip(), head)
                        self.git("reset", "-q", "--hard", head)
                    else:
                        self.assertEqual(code, 1, out + err)
                        self.assertEqual(self.head(), head)
                        self.assertEqual(self.stored(ref), current)
        # Both sides are exercised: a test that only ever accepted or refused proves nothing.
        self.assertGreater(seen[True], 0)
        self.assertGreater(seen[False], 0)
        self.assertEqual(offered["core/sso"][1], [])
        self.assertNotIn("done", offered["core/login"][1])
        self.assertNotIn("done", offered["core"][1])
        self.assertNotIn("done", offered["busy"][1])
        self.assertIn("done", offered["free"][1])


class PureTests(unittest.TestCase):
    def test_commit_message(self) -> None:
        self.assertEqual(act.commit_message("ws", "unclaim", "WS-01"), "ws: unclaim WS-01 (ws act)")
        self.assertEqual(act.commit_message("ws", "sync", None), "ws: sync (ws act)")

    def test_epic_commit_message_names_the_ref(self) -> None:
        self.assertEqual(act.epic_commit_message("epics", "epic-new", None),
                         "epic epics: epic-new (ws act)")
        self.assertEqual(act.epic_commit_message("core/login", "epic-status", "planned"),
                         "epic core/login: epic-status planned (ws act)")
        self.assertEqual(act.epic_commit_message("core", "link", "w1"),
                         "epic core: link w1 (ws act)")

    def test_epic_actions_are_the_four_epic_writes(self) -> None:
        self.assertEqual(act.EPIC_ACTIONS, ("epic-new", "epic-status", "link", "unlink"))
        self.assertFalse(set(act.EPIC_ACTIONS) & set(act.ACTIONS))

    def refusal(self, action: str, given: dict[str, object]) -> str:
        with self.assertRaises(Refused) as caught:
            act.check_misplaced(action, given)
        return str(caught.exception)

    def test_check_misplaced_names_cli_flags_as_given(self) -> None:
        self.assertEqual(self.refusal("pause", {"--ref": "core", "--title": None,
                                                "--expect-epics": "abc", "--task": None}),
                         "--ref, --expect-epics applies only to epic actions, not pause")
        self.assertEqual(self.refusal("link", {"--ref": "core", "--task": "X-01",
                                               "--expect-tasks": "abc"}),
                         "--task, --expect-tasks applies only to workstream actions, not link")

    def test_check_misplaced_names_body_fields_as_given(self) -> None:
        self.assertEqual(self.refusal("pause", {"action": "pause", "workstream": "w",
                                                "ref": "core", "expectEpics": ""}),
                         "ref, expectEpics applies only to epic actions, not pause")
        self.assertEqual(self.refusal("epic-status", {"action": "epic-status", "ref": "core",
                                                      "task": "X-01", "notes": None}),
                         "task applies only to workstream actions, not epic-status")

    def test_check_misplaced_passes_own_and_shared_and_absent_fields(self) -> None:
        act.check_misplaced("pause", {"workstream": "w", "expectRegistry": "r", "task": "X",
                                      "notes": "n", "expectTasks": "t", "ref": None})
        act.check_misplaced("epic-new", {"--ref": "x", "--title": "T", "--summary": "s",
                                         "--status": None, "--expect-epics": "",
                                         "--task": None, "-w": "w"})

    def test_check_checkout_scopes_dirty_paths_by_action(self) -> None:
        project = Project(root=Path("/repo"), config=Config(integration="trunk"))
        rows = [{"id": "a"}, {"id": "b"}]
        facts = {"branch": "trunk", "worktrees": [],
                 "dirtyTracking": ["workstreams/b/PROGRESS.md", "workstreams/tools/act.py"]}
        act.check_checkout(project, facts, "pause", "a", rows)
        with self.assertRaises(Refused):
            act.check_checkout(project, facts, "sync", "a", rows)
        with self.assertRaises(Refused):
            act.check_checkout(project, {"error": "git: gone"}, "pause", "a", rows)

    def test_actions_are_the_four_guarded_writes(self) -> None:
        self.assertEqual(act.ACTIONS, ("pause", "resume", "unclaim", "sync"))


if __name__ == "__main__":
    unittest.main()
