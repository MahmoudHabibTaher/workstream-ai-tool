import { expect, mock, test } from 'claude-code/testing'

// epic_followups EF-03: pause, resume, unclaim and sync send the revisions held when their
// confirm opened (R1, D-PIN). Names carry an EF03- prefix so EV-05's bare `C<n>:` links never
// match them (T2).

const ROOT = '/repo'
const WS = 'demo'
const TYPED = { command: 'workstreams', args: '', origin: { kind: 'composer' as const }, presentation: { isFullscreen: false, columns: 100 } }
const PANE = {
  plugin: 'workstreams-pane',
  component: 'Pane',
  requestId: 'workstreams',
  props: { title: 'Workstreams', isFocused: false, bodyColumns: 80, placement: 'dock', scroll: { offset: 0, bodyRows: 30 }, view: {} },
} as const

const TASK = {
  id: 'T-01', phase: 1, priority: 10, status: 'in-progress', title: 't', summary: 's', acceptanceText: [], verifyCommands: [{ label: 'v', command: 'v' }],
  files: [], notes: '', mode: 'background', requires: [], blockedBy: [], needsUserDecision: false, startedAt: '2026-11-01T00:00:00Z',
}
const STALE = {
  kind: 'stale-claim', level: 'warning', workstream: WS, task: 'T-01', message: 'claimed long ago',
  actions: [{ action: 'unclaim', workstream: WS, task: 'T-01' }],
}
const MOVED = /changed since this opened; ws act will refuse it/
const REFUSAL = 'refused: the registry changed since the pane read it'

type World = {
  revisions: { registry: string; tasks: Record<string, string> }
  acts: string[][]
  snaps: number
  mtime: number
  clock: { advance: (ms: number) => Promise<void> }
}

function result(exitCode: number, stdout: string, stderr = '') {
  return { value: { exitCode, stdout, stderr, isStdoutTruncated: false, isStderrTruncated: false } }
}

function snapshot(world: World) {
  const progress = { total: 1, todo: 0, 'in-progress': 1, blocked: 0, done: 0, deferred: 0 }
  return {
    snapshotVersion: 1, repoRoot: ROOT, integrationBranch: 'trunk',
    registry: [{ id: WS, title: WS, summary: '', status: 'active', dependsOn: [], progress, progressStale: true, launches: [] }],
    watch: [`${ROOT}/ws.json`],
    revisions: { registry: world.revisions.registry, tasks: { ...world.revisions.tasks } },
    health: [STALE], git: { branch: 'trunk' }, tasks: [TASK],
    wave: { state: 'stuck', phase: null, ids: [], open: ['T-01'], leftovers: ['T-01'] }, paths: {},
  }
}

// ws act as the judge: it refuses when a pinned hash no longer matches the files.
function engine(on: any): World {
  const world: World = {
    revisions: { registry: 'REG', tasks: { [WS]: 'TASKS', other: 'OTHER' } },
    acts: [], snaps: 0, mtime: 1, clock: mock.clock(on),
  }
  on('command.register', () => ({ value: { command: 'workstreams' } }))
  on('session.start', (_: unknown, e: { cwd: string }) => ({ cwd: e.cwd }))
  on('ui.open', () => ({ value: { isPlaced: true } }))
  on('ui.toast', () => ({ value: undefined }))
  on('fs.stat', () => ({ value: { kind: 'file', size: 1, mtimeMs: world.mtime, isLink: false } }))
  on('process.run', (_: unknown, e: { argv: string[] }) => {
    if (e.argv[1] === 'root') return result(0, `${ROOT}\n`)
    if (e.argv[1] === 'act') {
      const argv = [...e.argv.slice(2)]
      world.acts.push(argv)
      const at = (flag: string) => argv[argv.indexOf(flag) + 1]
      const stale = at('--expect-registry') !== world.revisions.registry || at('--expect-tasks') !== world.revisions.tasks[WS]
      return stale ? result(1, '', REFUSAL) : result(0, 'committed\n')
    }
    world.snaps += 1
    return result(0, JSON.stringify(snapshot(world)))
  })
  return world
}

async function openDetail($: any) {
  await $.session.start({ cwd: ROOT, surface: 'desktop', isInteractive: true })
  await $.command.run(TYPED)
  const ui = await $.ui.mount({ ...PANE, surface: 'desktop' })
  await ui.press({ key: `ws:${WS}` })
  return ui
}

// A shell changes the files while the confirm is open; the pane's poll notices and re-snapshots.
async function changeWhileOpen(world: World, revisions: World['revisions']) {
  await world.clock.advance(3000)
  world.revisions = revisions
  world.mtime += 1
  const before = world.snaps
  await world.clock.advance(3000)
  expect(world.snaps).toBe(before + 1)
}

test('EF03-C1: pause confirmed with nothing changed sends the hashes the screen was drawn with', async ($, on) => {
  const world = engine(on)
  const ui = await openDetail($)
  await ui.press({ key: 'act:pause' })
  expect(await ui.find({ type: 'Text', text: /This commits demo: pause on trunk/ })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: MOVED })).toBeUndefined()
  await ui.press({ key: 'confirm' })
  expect(world.acts).toEqual([['pause', '-w', WS, '--expect-registry', 'REG', '--expect-tasks', 'TASKS']])
  expect(await ui.find({ type: 'Text', text: /refused/ })).toBeUndefined()
  await ui.unmount()
})

test('EF03-C2: the registry changes while an unclaim confirm is open: the box says so, and Confirm sends the old hashes', async ($, on) => {
  const world = engine(on)
  const ui = await openDetail($)
  await ui.press({ key: 'health' })
  await ui.press({ key: 'act:unclaim:T-01' })
  expect(await ui.find({ type: 'Text', text: MOVED })).toBeUndefined()
  await changeWhileOpen(world, { registry: 'REG2', tasks: { [WS]: 'TASKS', other: 'OTHER' } })
  expect(await ui.find({ type: 'Text', text: MOVED })).toBeDefined()
  await ui.press({ key: 'confirm' })
  expect(world.acts).toEqual([['unclaim', '-w', WS, '--task', 'T-01', '--expect-registry', 'REG', '--expect-tasks', 'TASKS']])
  expect(await ui.find({ type: 'Text', text: /refused: the registry changed/ })).toBeDefined()
  await ui.unmount()
})

test('EF03-C3: the queue changes while a sync confirm is open: Confirm sends the old --expect-tasks', async ($, on) => {
  const world = engine(on)
  const ui = await openDetail($)
  await ui.press({ key: 'health' })
  await ui.press({ key: 'act:sync' })
  // Another workstream's queue moving is not this write's business.
  await changeWhileOpen(world, { registry: 'REG', tasks: { [WS]: 'TASKS', other: 'OTHER2' } })
  expect(await ui.find({ type: 'Text', text: MOVED })).toBeUndefined()
  await changeWhileOpen(world, { registry: 'REG', tasks: { [WS]: 'TASKS2', other: 'OTHER2' } })
  expect(await ui.find({ type: 'Text', text: MOVED })).toBeDefined()
  await ui.press({ key: 'confirm' })
  expect(world.acts).toEqual([['sync', '-w', WS, '--expect-registry', 'REG', '--expect-tasks', 'TASKS']])
  expect(await ui.find({ type: 'Text', text: /refused/ })).toBeDefined()
  await ui.unmount()
})

test('EF03-C4: Cancel sends nothing, and the next confirm pins the hashes current when it opens', async ($, on) => {
  const world = engine(on)
  const ui = await openDetail($)
  await ui.press({ key: 'act:pause' })
  await changeWhileOpen(world, { registry: 'REG2', tasks: { [WS]: 'TASKS2' } })
  expect(await ui.find({ type: 'Text', text: MOVED })).toBeDefined()
  await ui.press({ key: 'cancel' })
  expect(world.acts).toEqual([])
  await ui.press({ key: 'act:pause' })
  expect(await ui.find({ type: 'Text', text: MOVED })).toBeUndefined()
  await ui.press({ key: 'confirm' })
  expect(world.acts).toEqual([['pause', '-w', WS, '--expect-registry', 'REG2', '--expect-tasks', 'TASKS2']])
  expect(await ui.find({ type: 'Text', text: /refused/ })).toBeUndefined()
  await ui.unmount()
})
