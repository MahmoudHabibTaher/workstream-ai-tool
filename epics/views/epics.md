# Epics in the views

Feature `views/epics` of epic `views`, written 2026-12-09. Its status lives in the index: `ws epic show views/epics`. Only `ws close` marks it done.

**Summary:** The pane, web UI, VS Code and JetBrains show the epic tree and create, set status on and link epics and features through ws act.

## Description

On every surface (the Claude Code pane, the web UI, VS Code and JetBrains) a person sees the epic and feature tree with each item's shown status, the workstreams linked to it and, for a feature, which closed workstream implemented it. They open a spec, create an epic or feature, set a stored status and link or unlink a workstream, each as one guarded `ws act` commit. Built by epic_views (record 0025) and finished by epic_followups (record 0026): the id rule stated and checked before the title, a write's warning kept on screen, redraw on an uncommitted epics change, and the pane's confirms pinned to the revisions they opened with.

## Requirements

### R1: Every surface shows the epic tree
Each epic with its features, shown status, linked workstreams and "Implemented by", and its spec.

### R2: Every surface creates an epic or a feature, asking the id first
The id question states the snapshot's `idRule`, and a bad id is refused before the title is asked.

### R3: Every surface sets a stored status, offering only what would be accepted
The choices come from the CLI.

### R4: Every surface links and unlinks a workstream to an epic or feature
Only workstreams that can be linked or unlinked are offered.

### R5: Every write is one guarded, committed `ws act`
Refused, with nothing written, on another branch, with a dirty registry or epics path, or when what the view drew has changed; a warning the write prints stays visible as a warning.

### R6: Every surface redraws on an uncommitted change to the epics index

## Acceptance criteria

### AC1: On a sample, each surface shows the tree, creates an epic and a feature, sets a status, and links and unlinks a workstream (0025)

### AC2: "My feature" is refused before the title on every surface that asks for an id (0026)

### AC3: A write made while the registry or epics index changed underneath is refused and HEAD does not move (0025, 0026)

### AC4: An uncommitted `epics/epics.json` edit redraws each surface without a refresh (0026; IntelliJ slow, see Left open)

## Rules

### RULE1: Every write goes through `ws act`, and every fact and choice a surface offers comes from the CLI

### RULE2: Revisions are pinned when a confirm opens

### RULE3: `snapshotVersion` stays 1; new snapshot keys go into `schema/snapshot.schema.json`
