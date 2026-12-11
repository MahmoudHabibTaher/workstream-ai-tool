# Views

Epic `views`, written 2026-12-08. Its status lives in the index beside it: `ws epic show views`.

**Summary:** UIs over the ws CLI: the Claude Code pane, the web UI and the IDE plugins.

## Description

People see and steer workstreams outside the terminal: the Claude Code pane, the web UI from `ws serve`, and the VS Code and JetBrains plugins. Each shows the registry, tasks and the epic tree from the CLI's snapshot, and writes only through `ws act`.

## Requirements

### R1: Every surface shows the registry, tasks and epic tree from the ws CLI

### R2: Every write is one guarded, committed `ws act`

### R3: Every surface redraws when the registry or the epics index changes

## Acceptance criteria

### AC1: `make test-mod`, `make test-vscode`, `make test-jetbrains` and `make test` pass

### AC2: A write made while the registry changed underneath is refused and HEAD does not move

## Rules

### RULE1: Every fact comes from the ws CLI and every write from ws act

### RULE2: Repo text is shown as text

### RULE3: `snapshotVersion` stays 1; new snapshot keys go into `schema/snapshot.schema.json`
