// Every call the pane makes outside itself, all to the `ws` CLI, which stays the only source of
// truth: the pane draws what it returns and writes only through `ws act`.
import type { EngineInterface } from 'claude-code'

import type { Check, Confirm, EpicConfirm, ReviewData, Snapshot } from '../types'

const WS = 'ws'
const NO_WS = 'ws is not on the PATH this app runs commands with. Install it, then run /workstreams again.'

export type Loaded = { snapshot: Snapshot; error?: undefined } | { snapshot?: undefined; error: string }

// `ws root` knows which checkout holds the integration branch, so a session in a task's worktree
// still reads the live queue, and a project in a linked checkout still finds itself. An explicit
// root (`/workstreams <path>`) asks from there, which is how a scratch clone is pointed at.
export async function resolveRoot(
  $: EngineInterface,
  arg: string,
): Promise<{ root: string; problem?: undefined } | { root?: undefined; problem: string }> {
  const asked = arg.trim().replace(/\/+$/, '')
  const where = asked || 'this checkout'
  let ran
  try {
    ran = await $.process.run([WS, 'root'], asked ? { cwd: asked, timeoutMs: 60_000 } : { timeoutMs: 60_000 })
  } catch {
    return { problem: NO_WS }
  }
  if (ran.exitCode === 127) return { problem: NO_WS }
  if (ran.exitCode !== 0) return { problem: `${where} is not a workstream project (\`ws init\` sets one up); nothing opened.` }
  return { root: ran.stdout.trim() }
}

// The pane's only write: `ws act` refuses, writes and commits in one call. A refusal is its one
// stderr line, drawn as given. The revisions are the confirm's, pinned when it opened (R1).
export async function runAct(
  $: EngineInterface,
  root: string,
  ws: string,
  confirm: Confirm,
): Promise<{ line: string; refused: boolean }> {
  const argv = [WS, 'act', confirm.action, '-w', ws]
  if (confirm.task) argv.push('--task', confirm.task)
  argv.push('--expect-registry', confirm.revisions.registry)
  if (confirm.revisions.tasks) argv.push('--expect-tasks', confirm.revisions.tasks)
  try {
    const ran = await $.process.run(argv, { cwd: root, timeoutMs: 60_000 })
    if (ran.exitCode === 0) return { line: ran.stdout.trim(), refused: false }
    return { line: ran.stderr.trim() || `act exited ${ran.exitCode}`, refused: true }
  } catch (err) {
    return { line: `act did not run: ${String(err)}`, refused: true }
  }
}

// An epic write's argv. Each value is joined to its flag, so text starting with a dash stays
// one value (D024). Both revisions held when the flow opened go every time (D006, D026).
export function epicArgv(confirm: EpicConfirm): string[] {
  const argv = [WS, 'act', confirm.action]
  if (confirm.workstream) argv.push('-w', confirm.workstream)
  argv.push(`--ref=${confirm.ref}`)
  if (confirm.title !== null) argv.push(`--title=${confirm.title}`)
  if (confirm.summary !== null) argv.push(`--summary=${confirm.summary}`)
  if (confirm.status !== null) argv.push(`--status=${confirm.status}`)
  argv.push(`--expect-registry=${confirm.revisions.registry}`, `--expect-epics=${confirm.revisions.epics}`)
  return argv
}

export async function runActEpic(
  $: EngineInterface,
  root: string,
  confirm: EpicConfirm,
): Promise<{ line: string; refused: boolean }> {
  try {
    const ran = await $.process.run(epicArgv(confirm), { cwd: root, timeoutMs: 60_000 })
    if (ran.exitCode === 0) return { line: ran.stdout.trim(), refused: false }
    return { line: ran.stderr.trim() || `act exited ${ran.exitCode}`, refused: true }
  } catch (err) {
    return { line: `act did not run: ${String(err)}`, refused: true }
  }
}

// One task's review data; `file` adds that file's capped hunks. A git failure comes back inside
// the JSON as `error`, an unknown id as a non-zero exit.
export async function loadReview(
  $: EngineInterface,
  root: string,
  ws: string,
  task: string,
  file?: string,
): Promise<{ review?: ReviewData; error?: string }> {
  const argv = [WS, 'review', task, '-w', ws, ...(file ? ['--file', file] : [])]
  try {
    const ran = await $.process.run(argv, { cwd: root, timeoutMs: 60_000 })
    if (ran.exitCode !== 0) return { error: ran.stderr.trim() || `review exited ${ran.exitCode}` }
    return { review: JSON.parse(ran.stdout) as ReviewData }
  } catch (err) {
    return { error: `review did not run: ${String(err)}` }
  }
}

// `$.fs.read` rejects a missing file and one over 4 MiB.
export async function readText($: EngineInterface, path: string): Promise<{ text: string | null; error: string | null }> {
  try {
    return { text: String(await $.fs.read(path)), error: null }
  } catch (err) {
    return { text: null, error: `could not read ${path}: ${String(err)}` }
  }
}

// Runs with cwd set to the root, so a worktree session still reads the integration branch's files.
export async function loadSnapshot($: EngineInterface, root: string, id?: string): Promise<Loaded> {
  const argv = [WS, 'snapshot', ...(id ? ['-w', id] : [])]
  let ran
  try {
    ran = await $.process.run(argv, { cwd: root, timeoutMs: 60_000 })
  } catch (err) {
    return { error: `snapshot did not run: ${String(err)}` }
  }
  if (ran.exitCode !== 0) {
    return { error: ran.stderr.trim() || `snapshot exited ${ran.exitCode}` }
  }
  try {
    const parsed = JSON.parse(ran.stdout) as Snapshot
    if (parsed.snapshotVersion !== 1) {
      return { error: `snapshot version ${String(parsed.snapshotVersion)}; the pane reads 1` }
    }
    return { snapshot: parsed }
  } catch {
    return { error: 'snapshot printed no JSON' }
  }
}

// The pre-flight for one launch, before anything is filled. `ws launch check` exits 0 even when
// a blocking check fails; a non-zero exit is a call it refused, drawn as its stderr line.
export async function launchCheck(
  $: EngineInterface,
  root: string,
  ws: string,
  kind: string,
  task: string | null,
): Promise<{ checks: Check[]; error?: undefined } | { checks?: undefined; error: string }> {
  const argv = [WS, 'launch', 'check', '-w', ws, '--kind', kind, ...(task ? ['--task', task] : []), '--json']
  try {
    const ran = await $.process.run(argv, { cwd: root, timeoutMs: 60_000 })
    if (ran.exitCode !== 0) return { error: ran.stderr.trim() || `launch check exited ${ran.exitCode}` }
    return { checks: (JSON.parse(ran.stdout) as { checks: Check[] }).checks }
  } catch (err) {
    return { error: `launch check did not run: ${String(err)}` }
  }
}

// A pinned task's prompt. The snapshot's launches are a row's, so the CLI's text for run-task
// is the last argument of the command line it builds for this agent, as the JetBrains plugin
// reads it.
export const PROMPT_AGENT = 'claude-code'

export async function taskPrompt(
  $: EngineInterface,
  root: string,
  ws: string,
  task: string,
): Promise<{ prompt: string; error?: undefined } | { prompt?: undefined; error: string }> {
  const argv = [WS, 'launch', 'argv', '-w', ws, '--agent', PROMPT_AGENT, '--prompt-kind', 'run-task', '--task', task, '--json']
  try {
    const ran = await $.process.run(argv, { cwd: root, timeoutMs: 60_000 })
    if (ran.exitCode !== 0) return { error: ran.stderr.trim() || `launch argv exited ${ran.exitCode}` }
    const built = (JSON.parse(ran.stdout) as { argv: string[] }).argv
    const prompt = built[built.length - 1]
    return prompt ? { prompt } : { error: 'launch argv gave no prompt' }
  } catch (err) {
    return { error: `launch argv did not run: ${String(err)}` }
  }
}
