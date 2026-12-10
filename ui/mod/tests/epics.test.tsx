import { expect, mock, test } from 'claude-code/testing'

const ROOT = '/repo'
const SURFACES = ['terminal', 'desktop', 'vscode', 'mobile'] as const
const TYPED = { command: 'workstreams', args: '', origin: { kind: 'composer' as const }, presentation: { isFullscreen: false, columns: 100 } }

const PANE = {
  plugin: 'workstreams-pane',
  component: 'Pane',
  requestId: 'workstreams',
  props: { title: 'Workstreams', isFocused: false, bodyColumns: 80, placement: 'dock', scroll: { offset: 0, bodyRows: 30 }, view: {} },
} as const

const PROGRESS = { total: 1, todo: 1, 'in-progress': 0, blocked: 0, done: 0, deferred: 0 }

function row(id: string, status: string) {
  return { id, title: id, summary: '', status, dependsOn: [], progress: PROGRESS, progressStale: false, launches: [] }
}

function facts(id: string, status: string | null, extra: object = {}) {
  return { id, title: `${id} title`, summary: `${id} summary`, status, storedStatus: 'planned', workstreams: [],
    spec: `epics/views/${id}.md`, statusChoices: [], linkable: [], unlinkable: [], ...extra }
}

// Stand-ins for what the CLI decides: the pane must draw these lists, never its own.
function epics() {
  return [
    {
      ...facts('views', 'active', { spec: 'epics/views/EPIC.md', workstreams: ['alpha'], statusChoices: ['proposed', 'dropped'] }),
      features: [
        { ...facts('epics', 'done', { ref: 'views/epics', workstreams: ['alpha'] }),
          implementedBy: [{ workstream: 'alpha', commit: 'abc1234' }, { workstream: 'old', commit: null }] },
        { ...facts('tree', null, { ref: 'views/tree', storedStatus: 'proposed', linkable: ['beta'], unlinkable: [] }),
          implementedBy: [] },
      ],
    },
  ]
}

type World = {
  snaps: number
  epics: object[]
  revisions: { registry: string; tasks: object; epics: string }
  acts: string[][]
  refuse: string | null
  toasts: string[]
  reads: string[]
  asks: string[]
  answers: (string | null)[]
  mtime: number
  idRule: { pattern: string; text: string } | null
  out: string
  clock: { advance: (ms: number) => Promise<void> }
}

function result(exitCode: number, stdout: string, stderr = '') {
  return { value: { exitCode, stdout, stderr, isStdoutTruncated: false, isStderrTruncated: false } }
}

function engine(on: any): World {
  const world: World = {
    snaps: 0, epics: epics(), revisions: { registry: 'REG', tasks: {}, epics: 'EPI' },
    acts: [], refuse: null, toasts: [], reads: [], asks: [], answers: [], mtime: 1,
    idRule: null, out: 'committed abc: epic views/x: epic-new (ws act)\n',
    clock: mock.clock(on),
  }
  on('command.register', () => ({ value: { command: 'workstreams' } }))
  on('session.start', (_: unknown, e: { cwd: string }) => ({ cwd: e.cwd }))
  on('ui.open', () => ({ value: { isPlaced: true } }))
  on('ui.toast', (_: unknown, e: { text: string }) => {
    world.toasts.push(e.text)
    return { value: undefined }
  })
  on('fs.stat', () => ({ value: { kind: 'file', size: 1, mtimeMs: world.mtime, isLink: false } }))
  on('fs.read', (_: unknown, e: { path: string }) => {
    world.reads.push(e.path)
    return { value: `# spec of ${e.path}` }
  })
  // $.ui.ask is an AskUserQuestion call: an answer is the text typed under Other, null a dismissal.
  on('tool.call', { tool: 'AskUserQuestion' }, (_: unknown, e: { questions: { question: string }[] }) => {
    const question = e.questions[0].question
    world.asks.push(question)
    const answer = world.answers.shift() ?? null
    if (answer === null) return { deny: 'dismissed' }
    return { result: { questions: e.questions, answers: { [question]: answer } } }
  })
  on('process.run', (_: unknown, e: { argv: string[] }) => {
    if (e.argv[1] === 'root') return result(0, `${ROOT}\n`)
    if (e.argv[1] === 'act') {
      world.acts.push([...e.argv.slice(2)])
      return world.refuse ? result(1, '', world.refuse) : result(0, world.out)
    }
    world.snaps += 1
    return result(0, JSON.stringify({
      snapshotVersion: 1, repoRoot: ROOT, integrationBranch: 'trunk',
      registry: [row('alpha', 'active'), row('beta', 'planned')], watch: [`${ROOT}/ws.json`],
      revisions: world.revisions, health: [], git: { branch: 'trunk' }, epics: world.epics,
      ...(world.idRule ? { idRule: world.idRule } : {}),
    }))
  })
  return world
}

async function open($: any, surface: (typeof SURFACES)[number]) {
  await $.session.start({ cwd: ROOT, surface: 'desktop', isInteractive: true })
  await $.command.run(TYPED)
  const ui = await $.ui.mount({ ...PANE, surface })
  await ui.press({ key: 'epics' })
  return ui
}

for (const surface of SURFACES) {
  test(`C1: the Registry's Epics button opens the tree with statuses and linked workstreams (${surface})`, async ($, on) => {
    engine(on)
    const ui = await open($, surface)
    expect((await ui.find({ key: 'epic:views' }))?.text).toContain('views: views title active · alpha')
    expect((await ui.find({ key: 'epic:views/epics' }))?.text).toContain('epics: epics title done · alpha')
    // A null shown status shows the stored one (D022).
    expect((await ui.find({ key: 'epic:views/tree' }))?.text).toContain('tree: tree title proposed')
    await ui.press({ key: 'back' })
    expect(await ui.find({ key: 'epics' })).toBeDefined()
    await ui.unmount()
  })
}

test('C1: with no epics the tree says so', async ($, on) => {
  const world = engine(on)
  world.epics = []
  const ui = await open($, 'desktop')
  expect(await ui.find({ type: 'Text', text: /No epics yet/ })).toBeDefined()
  await ui.unmount()
})

for (const surface of SURFACES) {
  test(`C2: a feature's page shows its spec and an Implemented by line per closing workstream (${surface})`, async ($, on) => {
    const world = engine(on)
    const ui = await open($, surface)
    await ui.press({ key: 'epic:views/epics' })
    expect(world.reads).toEqual([`${ROOT}/epics/views/epics.md`])
    expect(await ui.find({ type: 'Text', text: /# spec of \/repo\/epics\/views\/epics.md/ })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: /Implemented by alpha \(abc1234\)/ })).toBeDefined()
    expect(await ui.find({ type: 'Text', text: /Implemented by old \(no commit\)/ })).toBeDefined()
    // A done feature is offered nothing: the snapshot's lists are empty.
    expect(await ui.find({ key: 'epic-status' })).toBeUndefined()
    expect(await ui.find({ key: 'epic-new-feature' })).toBeUndefined()
    await ui.unmount()
  })
}

test('C3: three answered asks send one epic-new, each value one argument', async ($, on) => {
  const world = engine(on)
  const ui = await open($, 'desktop')
  await ui.press({ key: 'epic:views' })
  world.answers = ['tags', '-dash title', 'Tag the rows']
  await ui.press({ key: 'epic-new-feature' })
  expect(world.asks.length).toBe(3)
  expect(world.acts).toEqual([])
  expect(await ui.find({ type: 'Text', text: /This commits epic views\/tags: epic-new on trunk/ })).toBeDefined()
  await ui.press({ key: 'confirm' })
  expect(world.acts).toEqual([
    ['epic-new', '--ref=views/tags', '--title=-dash title', '--summary=Tag the rows', '--expect-registry=REG', '--expect-epics=EPI'],
  ])
  expect(world.toasts.length).toBe(1)
  await ui.unmount()
})

test('C3: the write sends the revisions held when the first ask opened, not the latest', async ($, on) => {
  const world = engine(on)
  const ui = await open($, 'desktop')
  world.answers = ['ops', 'Ops', 'Run it']
  await ui.press({ key: 'epic-new' })
  // A shell changes the index while the confirm is open; the pane's poll re-snapshots.
  world.revisions = { registry: 'REG', tasks: {}, epics: 'EPI2' }
  const before = world.snaps
  await world.clock.advance(3000)
  world.mtime = 2
  await world.clock.advance(3000)
  expect(world.snaps).toBe(before + 1)
  expect(await ui.find({ type: 'Text', text: /changed since this opened; ws act will refuse it/ })).toBeDefined()
  await ui.press({ key: 'confirm' })
  expect(world.acts).toEqual([['epic-new', '--ref=ops', '--title=Ops', '--summary=Run it', '--expect-registry=REG', '--expect-epics=EPI']])
  await ui.unmount()
})

test('C3: a dismissed ask, or a label instead of text, sends nothing', async ($, on) => {
  const world = engine(on)
  const ui = await open($, 'desktop')
  for (const answers of [[null], ['tags', null], ['tags', 'Tags', null], ['Cancel'], ['tags', 'Not now']]) {
    world.answers = [...answers]
    world.asks = []
    await ui.press({ key: 'epic-new' })
    expect(world.asks.length).toBe(answers.length)
    expect(await ui.find({ key: 'confirm' })).toBeUndefined()
  }
  expect(world.acts).toEqual([])
  await ui.unmount()
})

for (const surface of SURFACES) {
  test(`C4: Link lists only linkable workstreams and sends link with the pinned revisions (${surface})`, async ($, on) => {
    const world = engine(on)
    const ui = await open($, surface)
    await ui.press({ key: 'epic:views/tree' })
    expect(await ui.find({ key: 'epic-unlink' })).toBeUndefined()
    await ui.press({ key: 'epic-link' })
    expect(await ui.find({ key: 'pick:beta' })).toBeDefined()
    expect(await ui.find({ key: 'pick:alpha' })).toBeUndefined()
    await ui.press({ key: 'pick:beta' })
    expect(await ui.find({ type: 'Text', text: /This commits epic views\/tree: link beta on trunk/ })).toBeDefined()
    expect(world.acts).toEqual([])
    await ui.press({ key: 'confirm' })
    expect(world.acts).toEqual([['link', '-w', 'beta', '--ref=views/tree', '--expect-registry=REG', '--expect-epics=EPI']])
    await ui.unmount()
  })
}

test('C4: Set status offers exactly the row statusChoices', async ($, on) => {
  const world = engine(on)
  const ui = await open($, 'desktop')
  await ui.press({ key: 'epic:views' })
  await ui.press({ key: 'epic-status' })
  for (const status of ['proposed', 'dropped']) expect(await ui.find({ key: `pick:${status}` })).toBeDefined()
  expect(await ui.find({ key: 'pick:done' })).toBeUndefined()
  await ui.press({ key: 'pick:dropped' })
  await ui.press({ key: 'confirm' })
  expect(world.acts).toEqual([['epic-status', '--ref=views', '--status=dropped', '--expect-registry=REG', '--expect-epics=EPI']])
  await ui.unmount()
})

test('C5: a refused act shows its line and the screen redraws from a fresh snapshot', async ($, on) => {
  const world = engine(on)
  const ui = await open($, 'desktop')
  await ui.press({ key: 'epic:views/tree' })
  await ui.press({ key: 'epic-link' })
  await ui.press({ key: 'pick:beta' })
  world.refuse = 'refused: the epics index changed since it was drawn; refresh and try again'
  // The fresh snapshot has beta linked, so the page offers Unlink and no longer Link.
  world.epics = epics()
  const tree = (world.epics[0] as { features: { linkable: string[]; unlinkable: string[]; workstreams: string[] }[] }).features[1]
  tree.linkable = []
  tree.unlinkable = ['beta']
  tree.workstreams = ['beta']
  const before = world.snaps
  await ui.press({ key: 'confirm' })
  expect(world.acts.length).toBe(1)
  expect(world.snaps).toBe(before + 1)
  expect(await ui.find({ type: 'Text', text: /refused: the epics index changed since it was drawn/ })).toBeDefined()
  expect(world.toasts).toEqual([])
  expect(await ui.find({ key: 'epic-link' })).toBeUndefined()
  expect(await ui.find({ key: 'epic-unlink' })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: /Linked: beta/ })).toBeDefined()
  await ui.unmount()
})

// epic_followups EF-04: the id rule and a success's warning (R3, R4). Named EF04- so EV-05's
// bare `C<n>:` links never match them (T2).
const RULE = { pattern: '^[a-z][a-z0-9_-]*$', text: 'ids are lower-case letters, digits, - or _, starting with a letter' }

test('EF04-C1: the new feature id question states the rule from the snapshot', async ($, on) => {
  const world = engine(on)
  world.idRule = RULE
  const ui = await open($, 'desktop')
  await ui.press({ key: 'epic:views' })
  world.answers = [null]
  await ui.press({ key: 'epic-new-feature' })
  expect(world.asks.length).toBe(1)
  expect(world.asks[0]).toContain("What is the new feature under views's id?")
  expect(world.asks[0]).toContain(RULE.text)
  expect(world.acts).toEqual([])
  await ui.unmount()
})

test('EF04-C2: a bad id is asked again with the rule, the title is never asked, and nothing is sent', async ($, on) => {
  const world = engine(on)
  world.idRule = RULE
  const ui = await open($, 'desktop')
  await ui.press({ key: 'epic:views' })
  world.answers = ['My feature', null]
  await ui.press({ key: 'epic-new-feature' })
  expect(world.asks.length).toBe(2)
  expect(world.asks[1]).toContain("'My feature' is not a valid id")
  expect(world.asks[1]).toContain(RULE.text)
  expect(world.asks.some(q => /title/.test(q))).toBe(false)
  expect(world.acts).toEqual([])
  expect(await ui.find({ key: 'confirm' })).toBeUndefined()
  await ui.unmount()
})

test('EF04-C3: with no idRule the id is asked as before and any answer goes on to the title', async ($, on) => {
  const world = engine(on)
  const ui = await open($, 'desktop')
  await ui.press({ key: 'epic:views' })
  world.answers = ['My feature', 'Mine', 'One line']
  await ui.press({ key: 'epic-new-feature' })
  expect(world.asks).toEqual([
    "What is the new feature under views's id? Type it under Other.",
    "What is My feature's title? Type it under Other.",
    "What is My feature's one-line summary? Type it under Other.",
  ])
  expect(await ui.find({ type: 'Text', text: /This commits epic views\/My feature: epic-new on trunk/ })).toBeDefined()
  await ui.unmount()
})

test('EF04-C4: set status answering two lines toasts the first and keeps the second as a warning until the page is left', async ($, on) => {
  const world = engine(on)
  world.out = 'committed abc: epic views: epic-status planned (ws act)\nwarning: epics/views/EPIC.md still has placeholders\n'
  const ui = await open($, 'desktop')
  await ui.press({ key: 'epic:views' })
  await ui.press({ key: 'epic-status' })
  await ui.press({ key: 'pick:dropped' })
  await ui.press({ key: 'confirm' })
  expect(world.toasts).toEqual(['committed abc: epic views: epic-status planned (ws act)'])
  const warned = await ui.find({ type: 'Text', text: /warning: epics\/views\/EPIC.md still has placeholders/ })
  expect(warned).toBeDefined()
  expect(warned?.props?.color).toBe('warning')
  // The poll redraws; the warning stays.
  world.mtime = 2
  await world.clock.advance(3000)
  await world.clock.advance(3000)
  expect(await ui.find({ type: 'Text', text: /still has placeholders/ })).toBeDefined()
  await ui.press({ key: 'back' })
  expect(await ui.find({ type: 'Text', text: /still has placeholders/ })).toBeUndefined()
  await ui.unmount()
})
