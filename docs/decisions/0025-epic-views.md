# 0025: epic views puts epics on every surface

Workstream `epic_views`, 2026-12-09. [0024](0024-epics.md) gave epics and features to the CLI only. Now the Claude Code pane, the web UI, VS Code and IntelliJ draw the epic tree, open specs and make the four epic writes, all through `ws act`, so every surface commits the same way and refuses a stale view the same way. Scope was approved by the owner as D001.

## What changed

- **Snapshot** (EV-01). Each epic and feature carries its shown and stored status, linked workstreams, spec path, the statuses it may move to (`statusChoices`), and the workstreams it may link and unlink (`linkable`, `unlinkable`). A feature also lists `implementedBy` (D002 to D004). A surface draws only what the snapshot offers, so a done feature offers no status and a workstream's last epic is never offered for unlink.
- **Writes** (EV-02). `ws act epic-new`, `epic-status`, `link` and `unlink` take `--ref`, `--title`, `--summary` and `--status`, plus `--expect-epics` and `--expect-registry`. They commit `epic <ref>: <action>[ <detail>] (ws act)` and refuse when either revision has moved (D005 to D008).
- **`ws serve`** (EV-03). Adds `/api/act` for the epic actions and `/api/spec` for a spec's text (D009, D010).
- **Web UI** (EV-04). Adds an Epics screen, a page for each epic and feature with its rendered spec, and the writes, through the existing confirm overlay (D011, D012).
- **Pane** (EV-05). Adds an Epics screen and an epic page with its spec, plus New Feature, Set Status, Link and Unlink. The confirm pins the revisions the screen was drawn with.
- **VS Code** (EV-06, EV-07). Adds an Epics view in the Workstreams panel. Open Spec and the writes are on the row's context menu, and New Epic is on the view's title menu (D014 to D018, D024). Version 0.3.0.
- **IntelliJ** (EV-08, EV-09). Adds an Epics tab, second in the tool window, with a detail pane. Open Spec is on the toolbar and on double-click, and an Epic group sits on the toolbar, the tree popup and Tools > Workstreams (D019 to D021, D025 to D030). Version 0.3.0.
- **Shown status** (D022, the owner's call). Where the snapshot's shown status is null, a surface shows the stored status, then `unknown`.

## What was seen

The sample (D-PROOF) was built from a wheel: `ws` 0.2.0 installed in a clean venv, and a project with `[epics] required = true`. It has epic `views` with features `tree` (linked to alpha) and `legacy` (done, implemented by gamma), workstreams alpha and beta plus closed gamma, and `main` moved once. Each surface ran on its own copy, reset to the `sample-start` tag.

| Check | CLI (`ws act`) | Web UI | VS Code | IntelliJ | Pane (owner) |
|---|---|---|---|---|---|
| Tree draws | seen | seen | seen | seen | seen |
| Spec opens | seen (`/api/spec`) | seen | integration test | seen (Open Spec) | seen |
| Feature created | `fb52221 epic views/check: epic-new` | `f2edec0 epic views/check: epic-new` | integration test | headless test | `64a8d05 epic views/pane-check: epic-new` |
| Status set; done feature offers none | `17b672e … epic-status planned` | `741bbf6 … epic-status planned`; legacy offered none | logic test | `7dd09c0 epic views: epic-status planned`; legacy's menu had no Set Status | `4087f03` planned, `c9a1eb2` dropped; legacy offered Link and Unlink only |
| Link and unlink; last epic not offered | `1163ec8` link beta, `430c6ae` unlink beta | `b6b05fc` link beta, `72d7e66` unlink beta; views offered no unlink | logic test | `7f01aff` link beta, `d74d72f` unlink beta to views/legacy; the views row offered neither | `5f06fa6` link beta, `94733cf` unlink beta; views offered neither |
| Stale write refused, HEAD unmoved | refused, HEAD at `7783a4d` | 409 "Refused: stale view…", HEAD at `81dbca2` | integration test | "refused: stale view: the epics index changed since it was drawn; re-snapshot", HEAD at `615004a` | "refused: stale view: the epics index changed since it was drawn; re-snapshot", HEAD at `875f977` |

How each was seen:

- **CLI and web UI.** These ran by script and in the in-app browser: the four writes, then a write refused after a shell commit.
- **IntelliJ.** This ran by screen control in a sandbox IDE (`runIde`) carrying the 0.3.0 plugin. Every check was made by clicking except creating a feature, which needs a typed title. The headless `EpicsViewTest` covers that, and so do the cancel and stale paths. For the stale check, `epics.json` was committed from a shell while the link confirm was open. Confirm was then refused, and HEAD stayed on the shell commit with a clean tree.
- **VS Code.** The tree was seen in an isolated profile with the 0.3.0 `.vsix`. Open Spec, New Feature, Set Status, Link and Unlink are on the row's context menu, which screen control can't open at the IDE's permission tier. The `epics` integration case in `runTest.ts` covers the tree, Open Spec, New Feature, cancel and the stale refusal; status and unlink are covered as logic tests. The owner accepted the tests as the check for these, rather than trying the menu by hand.
- **Pane.** The owner drove it in the Claude Code desktop app, with `/reload-plugins` and `/workstreams`, on its own copy. The first New Feature was refused because the id given was a title (see Left open). The second, with a lower-case id, went through, as did the rest. For the stale check, the owner committed `epics.json` from a terminal with a confirm open, and Confirm was refused. `make test-mod` covers C1 to C5.

`make test`, `make test-mod`, `make test-vscode` and `make test-jetbrains` pass on the merged tree.

## Left open

- **The pane's existing four writes have unpinned confirms (T9).** Pause, resume, unclaim and sync in the pane send the latest revisions when Confirm is pressed (`confirmAct` in `ui/mod/hooks/register.tsx`), not those held when the confirm opened, so a change made while it is open goes through. The epic writes pin at open. Bringing the four up to the same rule is its own change.
- **Live redraw.** The snapshot's `watch` list (`watch_paths` in `src/workstream/snapshot.py`) names the registry and a workstream's files but not `epics/epics.json`. So the pane, VS Code and IntelliJ don't redraw on a change to the epics index alone until something else moves or the user refreshes. The web UI did redraw. A stale write is still refused, so this costs a refresh, not a wrong commit.
- **The pane's id question gives no format.** New Feature asks "What is the new feature under views's id?" and says nothing of the rule. The owner answered "My awesome new feature", and only after the title, summary and confirm did `ws act` refuse it: "ids are lower-case letters, digits, - or _, starting with a letter". The CLI should stay the judge, but the question should state the rule, as the web UI's and IDEs' inputs could too.
- **"Implemented by" shows twice** on the web UI's feature page.
- **The schema's `statusChoices` description** still says `ws epic status`, where the writes now go through `ws act epic-status`.
- **`/api/act` ignores epic-only fields** sent with a workstream action, where it could refuse them.
- **Placeholders in the sample.** Moving a spec to planned makes `ws validate` report its template placeholders (0024, D002). The CLI's commit message warns about them. The sample's specs were never filled in, so `ws validate` fails on it from the start, and the plan's "`ws validate` stays clean" could not be shown there.
- **Flaky test.** `ReviewViewTest > testABinaryFileOpensNoDiffAndSaysSo` failed once during EV-08 and passed on rerun (T14).
- **`ws update --files`** was added on `main` as 8e1eaf1, outside any task, so the owner's widening (D013, D023, D024) could be recorded without hand-editing the queue.
