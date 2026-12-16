"""The base overlay: the task's base with only the branch's test files laid on top.

`ws verify` runs each case's linked tests here as well as on the branch. A test that passes on
the branch and fails here was made to pass by the branch's code, not written to pass already
(0022's D-RED). A case marked `holds` asks the opposite: its test passes on both sides.

The base is the merge base of the integration branch and HEAD, not the claim's `baseCommit`: the
branch starts on claim's own commit and a worker may merge the integration branch in later.

The checkout is built like `verify.code_tree`'s index, not with `git worktree add`: a registered
worktree would show up as someone's work, and a crash would leave it there. A throwaway index
reads the base's tree, `checkout-index` writes it to a temporary folder, the changed test files
are copied from the working tree (verify runs on uncommitted code, untracked files included) or
deleted, `[cases] setup` runs there, and the folder goes on exit.

What this can't see: a linked test from a file outside `[cases] tests` isn't laid on top, so on
the base it is either the base's version or missing, and a missing test fails like a red one.
"""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from fnmatch import fnmatch
from pathlib import Path

from workstream import gitutil, worktree
from workstream.errors import WsError
from workstream.project import Project

ADDED, MODIFIED, DELETED = "added", "modified", "deleted"


def base_of(project: Project) -> str:
    """The commit the branch's work starts from: the merge base of the integration branch and
    HEAD. "" when git can't say (no such branch, or no common history)."""
    try:
        proc = gitutil.run(project.root, "merge-base", project.config.integration, "HEAD")
    except OSError:
        return ""
    return proc.stdout.strip() if proc.returncode == 0 else ""


def _matches(path: str, globs: tuple[str, ...] | list[str]) -> bool:
    """A path, a folder or a glob, as `gates.out_of_scope` reads a task's files."""
    return any(path == g or path.startswith(g.rstrip("/") + "/") or fnmatch(path, g)
               for g in globs)


def changed_tests(project: Project, base: str, globs: tuple[str, ...] | list[str]
                  ) -> list[tuple[str, str]]:
    """(path, added | modified | deleted) for each file matching a glob that differs between the
    base and the working tree, untracked files included, sorted by path."""
    root = project.root
    diff = gitutil.run(root, "diff", "--name-status", "--no-renames", "-z", base, "--")
    if diff.returncode != 0:
        raise WsError(f"can't compare the working tree with {base[:12]}: {diff.stderr.strip()}")
    words = diff.stdout.split("\0")
    found: dict[str, str] = {}
    for status, path in zip(words[0::2], words[1::2]):
        kind = {"A": ADDED, "D": DELETED}.get(status[:1], MODIFIED)
        found[path] = kind
    untracked = gitutil.run(root, "ls-files", "--others", "--exclude-standard", "-z").stdout
    for path in filter(None, untracked.split("\0")):
        found[path] = ADDED
    return sorted((path, kind) for path, kind in found.items() if _matches(path, globs))


def _run_setup(project: Project, path: Path) -> None:
    """`[cases] setup`, in the base checkout. Raises WsError naming the command that failed."""
    main = worktree.integration_checkout(project)
    for command in project.config.case_setup:
        expanded = (command.replace("{main}", shlex.quote(str(main)))
                    .replace("{base}", shlex.quote(str(path))))
        try:
            done = subprocess.run(expanded, shell=True, cwd=path, capture_output=True, text=True,
                                  errors="replace", stdin=subprocess.DEVNULL,
                                  timeout=project.config.verify_timeout)
        except subprocess.TimeoutExpired:
            raise WsError(f"[cases] setup timed out: {expanded}") from None
        if done.returncode != 0:
            last = (done.stderr or done.stdout).strip().splitlines()
            raise WsError(f"[cases] setup failed: {expanded}"
                          + (f": {last[-1]}" if last else f" (exit {done.returncode})"))


@contextmanager
def base_checkout(project: Project, base: str, changes: list[tuple[str, str]]) -> Iterator[Path]:
    """A temporary folder holding the base's files with each changed test file copied from the
    working tree, or deleted, and `[cases] setup` run in it. Removed on exit, however it ends.
    Raises WsError if git can't write the base or a setup command fails."""
    tmp = Path(tempfile.mkdtemp(prefix="ws-base-"))
    try:
        checkout = tmp / "base"
        env = {**os.environ, "GIT_INDEX_FILE": str(tmp / "index")}
        for step in (("read-tree", base), ("checkout-index", "-a", "-f", f"--prefix={checkout}/")):
            proc = gitutil.run(project.root, *step, env=env)
            if proc.returncode != 0:
                raise WsError(f"can't check out {base[:12]}: {proc.stderr.strip()}")
        checkout.mkdir(exist_ok=True)
        for path, kind in changes:
            target = checkout / path
            if kind == DELETED:
                if target.is_file() or target.is_symlink():
                    target.unlink()
                continue
            source = project.root / path
            if not (source.is_file() or source.is_symlink()):
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.is_symlink() or target.exists():
                target.unlink()
            shutil.copy2(source, target, follow_symlinks=False)
        _run_setup(project, checkout)
        yield checkout
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
