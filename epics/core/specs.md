# Epics and features

Feature `core/specs` of epic `core`, written 2026-12-08. Its status lives in the index: `ws epic show core/specs`. Only `ws close` marks it done.

**Summary:** Project-level specs that workstreams link to; closing records which features a workstream built.

## Description

Epics and features are specs in `epics/` that workstreams link to. `ws close` records which features a workstream implemented, and a worker's brief carries the rules of its features. Built by epics.

## Requirements

### R1: Closing a workstream names each linked feature as done or left open

## Acceptance criteria

### AC1: `ws close` refuses while a linked feature is unnamed

## Rules

### RULE1: No task branch writes the epics folder

### RULE2: Only ws close marks a feature done
