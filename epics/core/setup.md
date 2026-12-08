# Project setup

Feature `core/setup` of epic `core`, written 2026-12-08. Its status lives in the index: `ws epic show core/setup`. Only `ws close` marks it done.

**Summary:** ws init finds out what works by running it, and ws doctor says what's wrong.

## Description

`ws init` detects the stack, runs its likely commands on a clean tree and writes to the config only what it saw work. `ws doctor` checks the setup at any time. Built by project_adaptation.

## Requirements

### R1: ws init writes only commands it saw work

## Acceptance criteria

### AC1: On a fresh repo, `ws init` then `ws doctor` exits 0

## Rules

### RULE1: Nothing names a stack in Python or depends on a tool being installed
