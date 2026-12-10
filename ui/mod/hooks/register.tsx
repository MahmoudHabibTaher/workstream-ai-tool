// Routing, the /workstreams command and the pane's one render hook.
// State lives in $.state atoms: module variables die on a reload. The atoms
// and the flows that write them share this file because the engine's scan reads
// an atom only from a const of the file using it.
import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register, Timer } from 'claude-code'

import type {
  ActRequest,
  ActRevisions,
  Confirm,
  EpicConfirm,
  EpicPick,
  EpicRevisions,
  IdRule,
  Feed,
  FeedTab,
  Launch,
  Preflight,
  ReviewScreen,
  Snapshot,
  SpecText,
  View,
} from '../types'
import { launchCheck, loadReview, loadSnapshot, readText, resolveRoot, runAct, runActEpic, taskPrompt } from './data'
import { EpicConfirmBox, EpicPage, Epics, findRef, PickScreen } from './views/epics'
import { Detail, launchFill } from './views/detail'
import { RUN_TASK, TaskPage } from './views/task'
import { FeedScreen, lastPage } from './views/feed'
import { ConfirmBox, Health } from './views/health'
import { Registry } from './views/registry'
import { Review } from './views/review'
import { GAP } from './views/style'

const PANE = 'workstreams'
const TITLE = 'Workstreams'
const POLL_MS = 3000
const INITIAL_VIEW: View = {
  screen: 'registry',
  sub: 'tasks',
  ws: null,
  task: null,
  tab: 'handoff',
  page: 0,
  showDone: false,
  confirm: null,
  ref: null,
  pick: null,
  epicConfirm: null,
}

// Bump a shape tag whenever its value's fields change: a stored value under
// another tag is then read as the initial one.
const view = atom({ plugin: 'workstreams-pane', key: 'view' } as const, INITIAL_VIEW, { shape: 'view-8' })
const snapshot = atom({ plugin: 'workstreams-pane', key: 'snapshot' } as const, null as Snapshot | null, { shape: 'snapshot-5' })
const spec = atom({ plugin: 'workstreams-pane', key: 'spec' } as const, null as SpecText | null, { shape: 'spec-1' })
const feed = atom({ plugin: 'workstreams-pane', key: 'feed' } as const, null as Feed | null, { shape: 'feed-1' })
const review = atom({ plugin: 'workstreams-pane', key: 'review' } as const, null as ReviewScreen | null, { shape: 'review-1' })
const preflight = atom({ plugin: 'workstreams-pane', key: 'preflight' } as const, null as Preflight | null, { shape: 'preflight-1' })
const root = atom({ plugin: 'workstreams-pane', key: 'root' } as const, null)
const error = atom({ plugin: 'workstreams-pane', key: 'error' } as const, null)
const actError = atom({ plugin: 'workstreams-pane', key: 'actError' } as const, null)
// A successful write's later lines: kept on screen as a warning, as a refusal is, until the
// person leaves the page or asks for another write (R4, D-WARN).
const actWarning = atom({ plugin: 'workstreams-pane', key: 'actWarning' } as const, null)
const isOpen = atom({ plugin: 'workstreams-pane', key: 'isOpen' } as const, false)

// Reports whether a snapshot landed, so a caller can hold a navigation back.
async function refresh($: EngineInterface, at: string, ws: string | null): Promise<boolean> {
  const loaded = await loadSnapshot($, at, ws ?? undefined)
  await update($, root, () => at)
  await update($, error, () => loaded.error ?? null)
  if (loaded.snapshot) await update($, snapshot, () => loaded.snapshot)
  return Boolean(loaded.snapshot)
}

async function loadTab($: EngineInterface, tab: FeedTab): Promise<Feed> {
  const snap = await read($, snapshot)
  const path = snap?.paths?.[tab]
  const loaded: Feed = path ? { tab, ...(await readText($, path)) } : { tab, text: null, error: `no ${tab} file` }
  await update($, feed, () => loaded)
  return loaded
}

async function openTab($: EngineInterface, tab: FeedTab) {
  const loaded = await loadTab($, tab)
  const page = tab === 'decisions' ? lastPage(loaded.text ?? '') : 0
  await update($, view, v => ({ ...v, screen: 'feed' as const, tab, page }))
}

async function reloadOpenScreen($: EngineInterface) {
  const at = await read($, root)
  const v = await read($, view)
  if (!at) return
  await refresh($, at, v.ws)
  if (v.screen === 'feed') await loadTab($, v.tab)
}

// Holds the screen until the data lands, as openWorkstream does.
async function openReview($: EngineInterface, ws: string, task: string) {
  const at = await read($, root)
  if (!at) return
  const loaded = await loadReview($, at, ws, task)
  await update($, actError, () => loaded.error ?? null)
  if (!loaded.review) return
  const path = loaded.review.evidence
  const evidence = path ? ((await readText($, path)).text ?? null) : null
  const screen: ReviewScreen = { review: loaded.review, evidence }
  await update($, review, () => screen)
  await update($, view, v => ({ ...v, screen: 'review' as const, task }))
}

async function openReviewFile($: EngineInterface, ws: string, task: string, file: string) {
  const at = await read($, root)
  if (!at) return
  const loaded = await loadReview($, at, ws, task, file)
  await update($, actError, () => loaded.error ?? null)
  if (loaded.review) await update($, review, s => (s && loaded.review ? { ...s, review: loaded.review } : s))
}

// A success toasts its line, a refusal stays on screen; both re-snapshot, as a
// refusal usually means the view was stale. Revisions are the confirm's, pinned
// when it opened (R1, D-PIN): the poll's newer snapshot is never sent.
async function confirmAct($: EngineInterface, ws: string, confirm: Confirm) {
  const at = await read($, root)
  await update($, view, v => ({ ...v, confirm: null }))
  if (!at) return
  const { line, refused } = await runAct($, at, ws, confirm)
  await showResult($, line, refused)
  await refresh($, at, ws)
}

// A refusal stays on screen as an error. A success toasts its first line and keeps the rest
// on screen as a warning (D-WARN); act's output is drawn as given.
async function showResult($: EngineInterface, line: string, refused: boolean) {
  const [first, ...rest] = refused ? [line] : line.split('\n')
  const warning = rest.map(l => l.trim()).filter(Boolean).join('\n')
  await update($, actError, () => (refused ? line : null))
  await update($, actWarning, () => warning || null)
  if (!refused) await $.ui.toast(first)
}

async function clearNotes($: EngineInterface) {
  await update($, actError, () => null)
  await update($, actWarning, () => null)
}

// The revisions a workstream write expects: the registry's and that workstream's own queue's,
// from the snapshot drawn when its confirm opened (R1).
function pinnedAct(snap: Snapshot, ws: string): ActRevisions {
  return { registry: snap.revisions.registry, tasks: snap.revisions.tasks[ws] ?? '' }
}

// The revisions an epic write expects: the snapshot's when its flow opened (R5, T9).
function pinned(snap: Snapshot): EpicRevisions {
  return { registry: snap.revisions.registry, epics: snap.revisions.epics ?? '' }
}

async function openEpics($: EngineInterface) {
  const at = await read($, root)
  if (!at || !(await refresh($, at, null))) return
  await clearNotes($)
  await update($, view, v => ({ ...v, screen: 'epics' as const, ws: null, task: null, ref: null, pick: null }))
}

// The spec path is the snapshot's, repo-relative; the page holds until it is read.
async function loadSpec($: EngineInterface, ref: string) {
  const snap = await read($, snapshot)
  const found = snap ? findRef(snap, ref) : null
  if (!snap || !found) return
  const path = `${snap.repoRoot}/${(found.feature ?? found.epic).spec}`
  const loaded = await readText($, path)
  await update($, spec, () => ({ ref, ...loaded }))
}

async function openRef($: EngineInterface, ref: string) {
  await clearNotes($)
  await loadSpec($, ref)
  await update($, view, v => ({ ...v, screen: 'epic' as const, ref, pick: null }))
}

// ui.ask's labels end the flow; the answer is the text typed under "Other". A dismissal rejects.
const ASK_LABELS = ['Cancel', 'Not now']

async function askText($: EngineInterface, question: string, header: string): Promise<string | null> {
  let answer: string
  try {
    answer = await $.ui.ask(question, { options: ASK_LABELS, header })
  } catch {
    return null
  }
  const text = answer.trim()
  return !text || ASK_LABELS.includes(text) ? null : text
}

// The snapshot's rule, as a check; none when the CLI sent no rule or a pattern JS can't read.
function idCheck(rule: IdRule | undefined): RegExp | null {
  if (!rule) return null
  try {
    return new RegExp(rule.pattern)
  } catch {
    return null
  }
}

// The id question states the snapshot's rule and asks again on a bad id, before any title
// (R3, D-IDRULE). askText trims, as the rule's pattern needs (T5). With no rule, as before.
async function askId($: EngineInterface, rule: IdRule | undefined, question: string): Promise<string | null> {
  const check = idCheck(rule)
  const stated = rule ? ` (${rule.text})` : ''
  let asked = `${question}${stated} Type it under Other.`
  for (;;) {
    const id = await askText($, asked, 'Id')
    if (id === null || !check || check.test(id)) return id
    asked = `'${id}' is not a valid id: ${rule?.text}. ${question} Type it under Other.`
  }
}

// Three asks, then the confirm; the revisions are those held when the first ask opened (C3).
async function newRef($: EngineInterface, epic: string | null) {
  const snap = await read($, snapshot)
  if (!snap) return
  await clearNotes($)
  const revisions = pinned(snap)
  const what = epic ? `feature under ${epic}` : 'epic'
  const id = await askId($, snap.idRule, `What is the new ${what}'s id?`)
  if (id === null) return
  const title = await askText($, `What is ${id}'s title? Type it under Other.`, 'Title')
  if (title === null) return
  const summary = await askText($, `What is ${id}'s one-line summary? Type it under Other.`, 'Summary')
  if (summary === null) return
  const ref = epic ? `${epic}/${id}` : id
  const confirm: EpicConfirm = { action: 'epic-new', ref, workstream: null, title, summary, status: null, revisions }
  await update($, view, v => ({ ...v, epicConfirm: confirm }))
}

async function startPick($: EngineInterface, kind: EpicPick['kind'], ref: string) {
  const snap = await read($, snapshot)
  if (!snap) return
  await clearNotes($)
  await update($, view, v => ({ ...v, pick: { kind, ref, revisions: pinned(snap) } }))
}

function pickConfirm(pick: EpicPick, value: string): EpicConfirm {
  const base = { ref: pick.ref, workstream: null, title: null, summary: null, status: null, revisions: pick.revisions }
  if (pick.kind === 'status') return { ...base, action: 'epic-status', status: value }
  return { ...base, action: pick.kind, workstream: value }
}

// As confirmAct: a success toasts, a refusal stays on screen, and both re-snapshot (C5).
async function confirmEpic($: EngineInterface, confirm: EpicConfirm) {
  const at = await read($, root)
  await update($, view, v => ({ ...v, epicConfirm: null }))
  if (!at) return
  const { line, refused } = await runActEpic($, at, confirm)
  await showResult($, line, refused)
  await refresh($, at, null)
  const v = await read($, view)
  if (v.screen === 'epic' && v.ref) await loadSpec($, v.ref)
}

// Checks first, and fills the box only when no blocking check failed. A row's launch carries
// its own prompt; run-task's comes from the CLI once the checks pass. Nothing is submitted.
async function prelaunch($: EngineInterface, ws: string, launch: Launch | null, task: string | null) {
  const at = await read($, root)
  if (!at) return
  const kind = launch?.kind ?? RUN_TASK
  const base: Preflight = { ws, kind, task, launch, checks: [], blocked: true, filled: false, error: null }
  const checked = await launchCheck($, at, ws, kind, task)
  if (checked.error !== undefined) {
    await update($, preflight, () => ({ ...base, error: checked.error }))
    return
  }
  const checks = checked.checks
  if (checks.some(c => c.blocking && !c.ok)) {
    await update($, preflight, () => ({ ...base, checks }))
    return
  }
  let text: string
  if (launch) text = launchFill(launch)
  else {
    const got = task ? await taskPrompt($, at, ws, task) : { error: 'run-task needs a task' }
    if (got.error !== undefined) {
      await update($, preflight, () => ({ ...base, checks, error: got.error ?? null }))
      return
    }
    text = got.prompt as string
  }
  await $.prompt.fill({ text })
  await update($, preflight, () => ({ ...base, checks, blocked: false, filled: true }))
}

async function recheck($: EngineInterface) {
  const pf = await read($, preflight)
  if (pf) await prelaunch($, pf.ws, pf.launch, pf.task)
}

// Module variables on purpose: a reload drops the old timer with them, and
// session.start starts a new one while the pane is open.
let cancelPoll: Timer | undefined
let seen = new Map<string, number>()
let isTicking = false

async function mtimeOf($: EngineInterface, path: string): Promise<number> {
  try {
    return (await $.fs.stat(path)).mtimeMs
  } catch {
    return -1
  }
}

async function tick($: EngineInterface) {
  if (isTicking) return
  isTicking = true
  try {
    const snap = await read($, snapshot)
    if (!snap) return
    let changed = false
    for (const path of snap.watch) {
      const mtime = await mtimeOf($, path)
      const before = seen.get(path)
      if (before !== undefined && before !== mtime) changed = true
      seen.set(path, mtime)
    }
    if (changed) await reloadOpenScreen($)
  } finally {
    isTicking = false
  }
}

function startPoll($: EngineInterface) {
  stopPoll()
  seen = new Map()
  cancelPoll = $.clock.every(POLL_MS, () => void tick($))
}

function stopPoll() {
  cancelPoll?.cancel()
  cancelPoll = undefined
}

// Holds the screen until its snapshot lands, so it never draws another
// workstream's tasks; a failure shows on the screen the person is on.
async function openWorkstream($: EngineInterface, id: string) {
  const at = await read($, root)
  if (!at || !(await refresh($, at, id))) return
  await update($, preflight, () => null)
  await update($, view, v => ({ ...v, screen: 'detail' as const, sub: 'tasks' as const, ws: id, task: null }))
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({
      name: 'workstreams',
      description: "Open the workstreams pane for this project (or a given clone's root)",
      argumentHint: '[root]',
    })
    const started = await next(e)
    if (await read($, isOpen)) startPoll($)
    return started
  })

  on('command.run', { command: 'workstreams' }, async ($, e) => {
    const found = await resolveRoot($, e.args)
    if (!found.root) return { text: found.problem }
    const at = found.root
    await update($, view, v => ({ ...v, screen: 'registry' as const, ws: null, task: null }))
    await refresh($, at, null)
    await $.ui.open({ id: PANE, title: TITLE })
    await update($, isOpen, () => true)
    startPoll($)
    return { text: `Workstreams pane opened for ${at}.` }
  })

  on('ui.close', { id: PANE }, async ($, e, next) => {
    stopPoll()
    if (e.origin.kind !== 'unload') await update($, isOpen, () => false)
    return next(e)
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const ui = $.ui.resolve(e)
    const { Box, Text } = ui
    const snap = await read($, snapshot)
    const failed = await read($, error)
    const at = await read($, root)
    const state = await read($, view)
    const text = await read($, feed)
    const now = await $.clock.now()
    const refusal = await read($, actError)
    const reviewing = await read($, review)
    const pf = await read($, preflight)
    const specText = await read($, spec)
    const warning = await read($, actWarning)
    const leave = () => void clearNotes($)
    const toRegistry = () => {
      leave()
      void update($, view, v => ({ ...v, screen: 'registry' as const, ws: null, task: null }))
    }
    const toDetail = () => {
      leave()
      void update($, view, v => ({ ...v, screen: 'detail' as const }))
    }
    const toTask = (id: string) => {
      leave()
      void update($, view, v => ({ ...v, screen: 'task' as const, task: id }))
    }
    const ask = (request: ActRequest) => {
      if (!snap || !state.ws) return
      const confirm: Confirm = { ...request, revisions: pinnedAct(snap, state.ws) }
      void clearNotes($)
      void update($, view, v => ({ ...v, confirm }))
    }

    return (
      <Box flexDirection="column" gap={GAP.screen} padding={GAP.section}>
        {failed && <Text color="error">{failed}</Text>}
        {refusal && <Text color="error">{refusal}</Text>}
        {warning && <Text color="warning">{warning}</Text>}
        {state.confirm &&
          state.ws &&
          ConfirmBox(ui, {
            ws: state.ws,
            branch: snap?.integrationBranch ?? 'the integration branch',
            confirm: state.confirm,
            moved:
              !!snap &&
              (snap.revisions.registry !== state.confirm.revisions.registry ||
                (snap.revisions.tasks[state.ws] ?? '') !== state.confirm.revisions.tasks),
            onConfirm: () => {
              if (state.ws && state.confirm) void confirmAct($, state.ws, state.confirm)
            },
            onCancel: () => void update($, view, v => ({ ...v, confirm: null })),
          })}
        {state.epicConfirm &&
          EpicConfirmBox(ui, {
            confirm: state.epicConfirm,
            branch: snap?.integrationBranch ?? 'the integration branch',
            moved:
              !!snap &&
              (snap.revisions.registry !== state.epicConfirm.revisions.registry ||
                (snap.revisions.epics ?? '') !== state.epicConfirm.revisions.epics),
            onConfirm: () => {
              if (state.epicConfirm) void confirmEpic($, state.epicConfirm)
            },
            onCancel: () => void update($, view, v => ({ ...v, epicConfirm: null })),
          })}
        {!snap && !failed && <Text dimColor>Run /workstreams to load the registry.</Text>}
        {!state.confirm && !state.epicConfirm && (
          <Box flexDirection="column">
        {snap &&
          state.screen === 'registry' &&
          Registry(ui, {
            snapshot: snap,
            view: state,
            onToggleDone: () => void update($, view, v => ({ ...v, showDone: !v.showDone })),
            onRefresh: () => {
              if (at) void refresh($, at, null)
            },
            onOpen: id => void openWorkstream($, id),
            onEpics: () => void openEpics($),
          })}
        {snap &&
          state.screen === 'epics' &&
          Epics(ui, {
            snapshot: snap,
            onBack: toRegistry,
            onOpen: ref => void openRef($, ref),
            onNewEpic: () => void newRef($, null),
          })}
        {snap &&
          state.screen === 'epic' &&
          state.ref &&
          !state.pick &&
          EpicPage(ui, {
            snapshot: snap,
            ref: state.ref,
            spec: specText,
            onBack: () => {
              leave()
              void update($, view, v => ({ ...v, screen: 'epics' as const, ref: null }))
            },
            onNewFeature: epic => void newRef($, epic),
            onPick: (kind, ref) => void startPick($, kind, ref),
          })}
        {snap &&
          state.screen === 'epic' &&
          state.pick &&
          PickScreen(ui, {
            snapshot: snap,
            pick: state.pick,
            onChoose: value => {
              const pick = state.pick
              if (pick) void update($, view, v => ({ ...v, pick: null, epicConfirm: pickConfirm(pick, value) }))
            },
            onCancel: () => void update($, view, v => ({ ...v, pick: null })),
          })}
        {snap &&
          state.screen === 'detail' &&
          state.ws &&
          Detail(ui, {
            ws: state.ws,
            snapshot: snap,
            view: state,
            now,
            onBack: toRegistry,
            onFeed: () => void openTab($, state.tab),
            onTask: toTask,
            onHealth: () => void update($, view, v => ({ ...v, screen: 'health' as const })),
            onPrompt: launch => {
              if (state.ws) void prelaunch($, state.ws, launch, null)
            },
            preflight: pf,
            onRecheck: () => void recheck($),
            onAct: ask,
            onSub: sub => void update($, view, v => ({ ...v, sub })),
            onDocument: tab => void openTab($, tab),
          })}
        {snap &&
          state.screen === 'task' &&
          state.ws &&
          state.task &&
          TaskPage(ui, {
            ws: state.ws,
            id: state.task,
            snapshot: snap,
            now,
            onBack: toDetail,
            onTask: toTask,
            onReview: id => {
              if (state.ws) void openReview($, state.ws, id)
            },
            onAct: ask,
            preflight: pf,
            onRunTask: id => {
              if (state.ws) void prelaunch($, state.ws, null, id)
            },
            onRecheck: () => void recheck($),
          })}
        {snap &&
          state.screen === 'health' &&
          state.ws &&
          Health(ui, { ws: state.ws, snapshot: snap, onBack: toDetail, onAct: ask })}
        {reviewing &&
          state.screen === 'review' &&
          state.ws &&
          Review(ui, {
            screen: reviewing,
            onBack: () => {
              leave()
              void update($, view, v => ({ ...v, screen: 'task' as const }))
            },
            onEvidence: () =>
              void update($, review, s => {
                if (!s) return s
                const { hunks: _hunks, ...rest } = s.review
                return { ...s, review: rest }
              }),
            onFile: path => {
              if (state.ws && state.task) void openReviewFile($, state.ws, state.task, path)
            },
          })}
        {state.screen === 'feed' &&
          state.ws &&
          FeedScreen(ui, {
            ws: state.ws,
            feed: text,
            view: state,
            onTab: tab => void openTab($, tab),
            onPage: page => void update($, view, v => ({ ...v, page })),
            onBack: toDetail,
          })}
          </Box>
        )}
      </Box>
    )
  })
}
