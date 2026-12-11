# Agent integrations

Epic `agents`, written 2026-12-08. Its status lives in the index beside it: `ws epic show agents`.

**Summary:** Each agent gets the skills from one source, and real agents are measured.

## Description

Each supported agent, Claude Code and Copilot CLI, gets the ws skills, the worker and its hook from one source through `ws adapt`, and real agents are measured: context load per role, imported transcripts, pilots and evals on a sample repo. For anyone running workstreams with either agent.

## Requirements

### R1: ws adapt installs every agent's skills, worker and hook from src/workstream/assets (adapters)

### R2: Each role's context load is measured against a budget on every agent (measurement)

### R3: Real-agent evals judge whole runs on a sample repo (measurement)

## Acceptance criteria

### AC1: `ws adapt claude-code --check` and `ws adapt copilot-cli --check` exit 0 on a current checkout

### AC2: `ws audit context` prints every role ok on both agents

### AC3: `make eval AGENT=claude-code` passes every scenario

## Rules

### RULE1: No agent's name in Python or the skills

### RULE2: Nothing in make test starts a real agent

### RULE3: Measure on real work, and build only what the measurement needs
