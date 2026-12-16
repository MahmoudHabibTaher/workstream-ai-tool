"""The base overlay: the task's base with only the branch's test files laid on top."""

from __future__ import annotations

from tests.helpers import WsTestCase
from workstream import overlay


class OverlayTests(WsTestCase):
    def setUp(self) -> None:
        super().setUp()
        (self.root / "tests").mkdir()
        (self.root / "tests" / "old.sh").write_text("old\n")
        (self.root / "tests" / "keep.sh").write_text("before\n")
        (self.root / "src.txt").write_text("base code\n")
        self.commit_all("base")
        self.base = self.git("rev-parse", "HEAD").strip()
        self.git("checkout", "-q", "-b", "task/t1")

    def test_a_deleted_test_is_gone_from_the_overlay_and_an_untracked_one_is_there(self) -> None:
        self.git("rm", "-q", "tests/old.sh")
        self.commit_all("drop old")
        (self.root / "tests" / "new.sh").write_text("new\n")
        (self.root / "tests" / "keep.sh").write_text("after\n")
        (self.root / "src.txt").write_text("branch code\n")
        project = self.project()
        self.assertEqual(overlay.base_of(project), self.base)
        changes = overlay.changed_tests(project, self.base, ["tests/**"])
        self.assertEqual(changes, [("tests/keep.sh", "modified"), ("tests/new.sh", "added"),
                                   ("tests/old.sh", "deleted")])
        with overlay.base_checkout(project, self.base, changes) as checkout:
            self.assertFalse((checkout / "tests" / "old.sh").exists())
            self.assertEqual((checkout / "tests" / "new.sh").read_text(), "new\n")
            self.assertEqual((checkout / "tests" / "keep.sh").read_text(), "after\n")
            self.assertEqual((checkout / "src.txt").read_text(), "base code\n")
            made = checkout
        self.assertFalse(made.exists())
        self.assertNotIn("ws-base-", self.git("worktree", "list", "--porcelain"))

    def test_a_folder_or_glob_matches_as_a_tasks_files_do(self) -> None:
        (self.root / "tests" / "new.sh").write_text("new\n")
        (self.root / "other.sh").write_text("x\n")
        project = self.project()
        self.assertEqual(overlay.changed_tests(project, self.base, ["tests"]),
                         [("tests/new.sh", "added")])
        self.assertEqual(overlay.changed_tests(project, self.base, ["*.sh"]),
                         [("other.sh", "added"), ("tests/new.sh", "added")])
        self.assertEqual(overlay.changed_tests(project, self.base, ["docs/**"]), [])

    def test_the_checkout_goes_even_when_the_body_raises(self) -> None:
        project = self.project()
        with self.assertRaises(RuntimeError):
            with overlay.base_checkout(project, self.base, []) as checkout:
                made = checkout
                raise RuntimeError("boom")
        self.assertFalse(made.exists())
