# Progress: Epic views follow-ups

Append-only log, newest entry on top: the date, the task, what changed, and a link to its evidence file.

Created 2026-12-10 from `main` at `217b83f`.

---

## 2026-12-10: EF-09: Prove it on the surfaces, and the record

Merged as `67a2c108c0`. Verified: test pass, make test-mod pass, make test-vscode pass, make test-jetbrains pass. [Evidence](evidence/EF-09.md).

## 2026-12-10: EF-04: Pane: id rule first, warnings kept on screen

Merged as `d7a8b574fc`. Verified: test pass, make test-mod pass. [Evidence](evidence/EF-04.md).

## 2026-12-10: EF-07: IntelliJ: id rule and warnings

Merged as `1e721ae3fe`. Verified: test pass, make test-jetbrains pass. [Evidence](evidence/EF-07.md).

## 2026-12-10: EF-06: VS Code: id rule, warnings, lock version

Merged as `c2049925a5`. Verified: test pass, make test-vscode pass. [Evidence](evidence/EF-06.md).

## 2026-12-10: EF-05: Web UI: id rule, warnings, Implemented by once

Merged as `a82c00dd38`. Verified: test pass. [Evidence](evidence/EF-05.md).

## 2026-12-10: EF-03: Pane: pin the four older writes' revisions

Merged as `d1e48a0595`. Verified: test pass, make test-mod pass. [Evidence](evidence/EF-03.md).

## 2026-12-10: EF-02: One misplaced-field check for CLI and /api/act

Merged as `b50f464b5c`. Verified: test pass. [Evidence](evidence/EF-02.md).

## 2026-12-10: EF-01: Snapshot: epics watched, id rule, schema wording

Merged as `c569248ad6`. Verified: test pass. [Evidence](evidence/EF-01.md).

## 2026-12-10: EF-08: IntelliJ: the review test's flake

Merged as `b7762d3978`. Verified: test pass, cd ui/jetbrains && n=0; for i in 1 2 3 4 5 6 7 8 9 10; do ./gradlew test --tests 'dev.workstream.jetbrains.ReviewViewTest.testABinaryFileOpensNoDiffAndSaysSo' --rerun-tasks -q && n=$((n+1)) || break; done; echo "FLAKE-CHECK $n/10"; [ "$n" = 10 ] pass. [Evidence](evidence/EF-08.md).
