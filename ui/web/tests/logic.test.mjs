// The page's pure helpers. `make test` runs these where Node exists and skips them where it
// doesn't; nothing that ships needs it.
import assert from 'node:assert/strict'
import { test } from 'node:test'

import {
  actNotes, ageOf, badgesOf, blockedLine, commitLine, epicCommitLine, epicBlocked, epicConfirm, epicIdError, epicLookup, epicRequest, epicWrites, fileNote, findingsFor, gateSummary, hrefs, lanes, neighbourFile, neighbours, offers, parseDiff,
  parseRoute, percent, rangeLine, splitRows, statLine, statusActions, waveLine,
} from '../../../src/workstream/assets/web/logic.js'
import { waveNotes } from '../../../src/workstream/assets/web/lanes.js'
import { actEpic } from '../../../src/workstream/assets/web/api.js'
import { confirmFields, view as epicsView } from '../../../src/workstream/assets/web/epics.js'

const task = (id, fields) => ({ id, phase: 1, priority: 10, status: 'todo', blockedBy: [], mode: 'background', ...fields })

test('the lanes screen says what is held back and blocked, and why', () => {
  const wave = { overlaps: [], leftovers: [], heldBack: [{ id: 'b', by: 'a', path: 'x.py' }] }
  const tasks = [
    task('a', { status: 'blocked', blockedReason: 'no key', notes: 'a hint' }),
    task('b'),
    task('c', { status: 'blocked', notes: 'old reason' }),
    task('d', { status: 'blocked', title: 'The title' }),
  ]
  assert.deepEqual(waveNotes(wave, tasks), [
    'b is held back: it shares x.py with a.',
    'a is blocked: no key',
    'c is blocked: old reason',
    'd is blocked: The title',
  ])
})

test('the task screen says why a task is blocked, and nothing when no reason is recorded', () => {
  assert.equal(blockedLine(task('a', { status: 'blocked', blockedReason: 'no key', notes: 'a hint' })), 'Blocked: no key')
  assert.equal(blockedLine(task('b', { status: 'blocked', blockedReason: null, notes: 'a hint', title: 'The title' })), '')
  assert.equal(blockedLine(task('c')), '')
})

test('the wave line says what state the queue is in', () => {
  assert.equal(waveLine({ state: 'finished' }), 'Queue finished')
  assert.equal(waveLine({ state: 'stuck', open: ['a', 'b'] }), 'Stuck: 2 open, none actionable')
  assert.equal(waveLine({ state: 'ready', phase: 2, ids: ['a'], leftovers: [] }), 'Phase 2: 1 ready')
  assert.equal(waveLine({ state: 'ready', phase: 2, ids: ['a'], leftovers: ['z'] }), 'Phase 2: 1 ready · 1 left over')
  assert.equal(waveLine(undefined), '')
})

test('ages read in the largest sensible unit', () => {
  const now = Date.parse('2026-11-03T12:00:00Z')
  assert.equal(ageOf('2026-11-03T11:30:00Z', now), '30m')
  assert.equal(ageOf('2026-11-03T02:00:00Z', now), '10h')
  assert.equal(ageOf('2026-10-30T12:00:00Z', now), '4d')
  assert.equal(ageOf('2026-11-03T13:00:00Z', now), '0m')
})

test('badges come from the task and the wave', () => {
  const tasks = [task('A', { status: 'done' }), task('B', { blockedBy: ['A', 'C'] }), task('C', { status: 'in-progress', startedAt: '2026-11-03T11:00:00Z' })]
  const now = Date.parse('2026-11-03T12:00:00Z')
  const texts = t => badgesOf(t, tasks, { ids: ['C'] }, now).map(b => b.text)
  assert.deepEqual(texts(tasks[1]), ['waits on C'])
  assert.deepEqual(texts(tasks[2]), ['★ ready', 'claimed 1h'])
  assert.deepEqual(texts(task('D', { mode: 'foreground', needsUserDecision: true })), ['foreground', 'needs decision'])
})

test('lanes go by phase, then priority', () => {
  const found = lanes([task('B', { phase: 2 }), task('C', { priority: 20 }), task('A', { priority: 5 })])
  assert.deepEqual(found.map(l => [l.phase, l.tasks.map(t => t.id)]), [[1, ['A', 'C']], [2, ['B']]])
})

test('closed rows are split from open ones', () => {
  const { open, closed } = splitRows([{ status: 'active' }, { status: 'done' }, { status: 'paused' }, { status: 'abandoned' }])
  assert.deepEqual([open.length, closed.length], [2, 2])
})

test('only what a finding lists is offered', () => {
  const health = [
    { workstream: 'w', task: 'T', level: 'warning', actions: [{ action: 'unclaim', workstream: 'w', task: 'T' }] },
    { workstream: null, task: null, level: 'warning', actions: [] },
    { workstream: 'x', task: null, level: 'error', actions: [] },
  ]
  assert.equal(offers(health, 'w', 'unclaim', 'T'), true)
  assert.equal(offers(health, 'w', 'unclaim', 'U'), false)
  assert.equal(offers(health, 'x', 'unclaim', 'T'), false)
  assert.equal(findingsFor(health, 'w').length, 2)
})

test('a status allows the writes ws act does', () => {
  assert.deepEqual(statusActions('planned'), ['pause'])
  assert.deepEqual(statusActions('active'), ['pause'])
  assert.deepEqual(statusActions('paused'), ['resume'])
  assert.deepEqual(statusActions('done'), [])
  assert.deepEqual(statusActions('abandoned'), [])
})

test('a commit line names the workstream, action and task', () => {
  assert.equal(commitLine('w', 'pause', null), 'w: pause')
  assert.equal(commitLine('w', 'unclaim', 'T'), 'w: unclaim T')
})

test('percent stays in range', () => {
  assert.equal(percent(1, 4), 25)
  assert.equal(percent(0, 0), 0)
  assert.equal(percent(9, 4), 100)
})

test('every address parses back to its screen', () => {
  assert.deepEqual(parseRoute('#/'), { screen: 'registry' })
  assert.deepEqual(parseRoute(''), { screen: 'registry' })
  assert.deepEqual(parseRoute('#/nonsense'), { screen: 'registry' })
  assert.deepEqual(parseRoute(hrefs.queue()), { screen: 'queue' })
  assert.deepEqual(parseRoute(hrefs.health()), { screen: 'health' })
  assert.deepEqual(parseRoute(hrefs.budget()), { screen: 'budget' })
  assert.deepEqual(parseRoute(hrefs.lanes('a b')), { screen: 'lanes', ws: 'a b' })
  assert.deepEqual(parseRoute(hrefs.task('w', 'T-1')), { screen: 'task', ws: 'w', task: 'T-1' })
  assert.deepEqual(parseRoute(hrefs.doc('w', 'plan')), { screen: 'doc', ws: 'w', doc: 'plan' })
  assert.deepEqual(parseRoute(hrefs.doc('w', 'other')), { screen: 'lanes', ws: 'w' })
  assert.deepEqual(parseRoute(hrefs.review('w', 'T')), { screen: 'review', ws: 'w', task: 'T', file: null })
  assert.deepEqual(parseRoute(hrefs.review('w', 'T', 'src/a b/c.py')), { screen: 'review', ws: 'w', task: 'T', file: 'src/a b/c.py' })
})

test('a diff keeps its line numbers on each side', () => {
  const text = [
    'diff --git a/f b/f', 'index 1..2 100644', '--- a/f', '+++ b/f',
    '@@ -10,3 +10,3 @@ def f():', ' same', '-old', '+new', '\\ No newline at end of file',
    '@@ -50 +50,2 @@', ' tail', '+added', '',
  ].join('\n')
  const { header, hunks } = parseDiff(text)
  assert.equal(header.length, 4)
  assert.deepEqual(hunks[0].lines.map(l => [l.kind, l.old, l.new]), [
    ['ctx', 10, 10], ['del', 11, null], ['add', null, 11], ['meta', null, null],
  ])
  assert.deepEqual(hunks[1].lines.map(l => [l.kind, l.old, l.new]), [['ctx', 50, 50], ['add', null, 51]])
  assert.equal(hunks[0].header, '@@ -10,3 +10,3 @@ def f():')
})

test('a removed or added line that looks like a header stays a line', () => {
  const { hunks } = parseDiff('@@ -1,2 +1,2 @@\n--- not a header\n+++ nor this\n')
  assert.deepEqual(hunks[0].lines.map(l => l.kind), ['del', 'add'])
})

test('a diff with no hunks is only its header', () => {
  const { header, hunks } = parseDiff('diff --git a/x b/x\nBinary files a/x and b/x differ\n')
  assert.deepEqual([header.length, hunks.length], [2, 0])
  assert.equal(fileNote(header), 'binary, no text diff')
  assert.equal(parseDiff('').hunks.length, 0)
  assert.equal(parseDiff(null).hunks.length, 0)
})

test('the header says when a file came or went', () => {
  assert.equal(fileNote(['new file mode 100644']), 'new file')
  assert.equal(fileNote(['deleted file mode 100644']), 'deleted file')
  assert.equal(fileNote(['index 1..2']), null)
})

test('gates add up to one line', () => {
  const gate = (ok, blocking) => ({ ok, blocking })
  assert.equal(gateSummary([gate(true, true)]).kind, 'good')
  assert.deepEqual(gateSummary([gate(false, false), gate(true, true)]), { kind: 'warn', text: 'Would land, with 1 warning' })
  assert.deepEqual(gateSummary([gate(false, true), gate(false, true), gate(false, false)]), { kind: 'bad', text: '2 checks would stop this landing' })
})

test('range and stat lines read plainly', () => {
  const sha = 'a'.repeat(40)
  assert.equal(rangeLine({ kind: 'none' }), 'No diff: this task has no commit or branch yet.')
  assert.equal(rangeLine({ kind: 'branch', from: sha, to: 'task/x' }), `branch: ${'a'.repeat(10)}...task/x`)
  assert.equal(rangeLine({ kind: 'merge', from: `${sha}^1`, to: sha }), `merge: ${'a'.repeat(10)}^1..${'a'.repeat(10)}`)
  assert.equal(statLine({ added: 2, removed: 1 }), '+2 −1')
  assert.equal(statLine({ added: null, removed: null }), 'binary')
})

test('moving through the queue and the files stops at the ends', () => {
  const tasks = [{ workstream: 'w', task: 'A' }, { workstream: 'w', task: 'B' }, { workstream: 'x', task: 'A' }]
  assert.deepEqual(neighbours(tasks, 'w', 'B'), { previous: tasks[0], next: tasks[2], entry: tasks[1] })
  assert.deepEqual(neighbours(tasks, 'w', 'A').previous, null)
  assert.deepEqual(neighbours(tasks, 'z', 'A').entry, null)
  const files = [{ path: 'a' }, { path: 'b' }]
  assert.equal(neighbourFile(files, 'a', 1), 'b')
  assert.equal(neighbourFile(files, 'b', 1), null)
  assert.equal(neighbourFile(files, 'a', -1), null)
})

// --- epics ---------------------------------------------------------------------------------

const feature = (id, fields) => ({ id, ref: `core/${id}`, status: 'proposed', statusChoices: [], linkable: [], unlinkable: [], ...fields })
const epicsIndex = [{ id: 'core', title: 'Core', status: 'active', statusChoices: [], linkable: [], unlinkable: [], features: [feature('login')] }]

test('C1: the epics addresses parse to the epics screen and its ref, and an unknown ref reads as not found', () => {
  assert.deepEqual(parseRoute('#/epics'), { screen: 'epics', ref: null })
  assert.deepEqual(parseRoute('#/epics/core'), { screen: 'epics', ref: 'core' })
  assert.deepEqual(parseRoute('#/epics/core/login'), { screen: 'epics', ref: 'core/login' })
  assert.equal(parseRoute(hrefs.epics('core/login')).ref, 'core/login')
  assert.equal(hrefs.epics(), '#/epics')
  assert.equal(epicLookup(epicsIndex, 'core/login').row.id, 'login')
  assert.equal(epicLookup(epicsIndex, 'core/login').epic.id, 'core')
  assert.equal(epicLookup(epicsIndex, 'core').row.id, 'core')
  for (const ref of ['nope', 'core/nope', 'nope/login', 'core/login/x']) {
    const found = epicLookup(epicsIndex, ref)
    assert.equal(found.row, undefined, ref)
    assert.equal(found.notFound, `No epic or feature called ${ref} in the epics index.`)
  }
})

test('C2: a status write is offered with exactly the statusChoices, and not at all when there are none', () => {
  const statusWrite = row => epicWrites(row).find(w => w.action === 'epic-status')
  assert.equal(statusWrite(feature('done-one', { status: 'done', statusChoices: [] })), undefined)
  assert.deepEqual(statusWrite(feature('x', { statusChoices: ['planned', 'dropped'] })).choices, ['planned', 'dropped'])
  assert.deepEqual(epicWrites(feature('none')), [])
})

test('C3: link offers exactly the linkable ids and unlink exactly the unlinkable ones', () => {
  const row = feature('x', { linkable: ['b', 'c'], unlinkable: ['a'], workstreams: ['a', 'd'] })
  const by = action => epicWrites(row).find(w => w.action === action)
  assert.deepEqual(by('link').choices, ['b', 'c'])
  assert.deepEqual(by('unlink').choices, ['a'])
  assert.equal(by('link').field, 'workstream')
  const box = epicConfirm({ action: 'unlink', ref: 'core/x', ...by('unlink'), revisions: { registry: 'r', tasks: {}, epics: 'e' } })
  assert.deepEqual(box.epic.choices, ['a'])
  assert.deepEqual(epicRequest(box), { action: 'unlink', ref: 'core/x', workstream: 'a' })
  assert.equal(epicWrites(feature('y', { linkable: [], unlinkable: ['a'] })).some(w => w.action === 'link'), false)
})

test('C4: a confirm opened before the snapshot refreshes sends the hashes it was opened with', async () => {
  let snapshot = { revisions: { registry: 'reg-1', tasks: { w: 't-1' }, epics: 'epics-1' } }
  const box = epicConfirm({ action: 'epic-status', ref: 'core/login', field: 'status', choices: ['planned', 'dropped'], revisions: snapshot.revisions })
  // A live update: in place, and then as a new snapshot.
  snapshot.revisions.registry = 'reg-2'
  snapshot.revisions.epics = 'epics-2'
  snapshot = { revisions: { registry: 'reg-3', tasks: {}, epics: 'epics-3' } }
  box.fields.status = 'dropped'
  const sent = []
  const realFetch = globalThis.fetch
  globalThis.fetch = async (url, init) => {
    sent.push({ url, init })
    return { status: 200, json: async () => ({ line: 'committed' }) }
  }
  try {
    assert.deepEqual(await actEpic({ ...epicRequest(box), revisions: box.revisions }), { line: 'committed' })
  } finally {
    globalThis.fetch = realFetch
  }
  assert.equal(sent.length, 1)
  assert.equal(sent[0].url, '/api/act')
  assert.equal(sent[0].init.method, 'POST')
  assert.deepEqual(JSON.parse(sent[0].init.body), {
    action: 'epic-status', ref: 'core/login', status: 'dropped', expectRegistry: 'reg-1', expectEpics: 'epics-1',
  })
})

test('an epic write names the commit ws act makes, and a new one sends its typed id, title and summary', () => {
  assert.equal(epicCommitLine('core/login', 'link', 'auth'), 'epic core/login: link auth')
  assert.equal(epicCommitLine('core', 'epic-new', null), 'epic core: epic-new')
  const box = epicConfirm({ action: 'epic-new', parent: 'core', revisions: { registry: 'r', tasks: {}, epics: '' } })
  Object.assign(box.fields, { id: ' signup ', title: 'Sign up', summary: 'New accounts' })
  assert.deepEqual(epicRequest(box), { action: 'epic-new', ref: 'core/signup', title: 'Sign up', summary: 'New accounts' })
  assert.equal(box.revisions.epics, '')
})

// --- EF-05: the id rule, a write's warning, and the implementer lines -----------------------

// Just enough of a document for the screens' builders: elements, text, listeners and text content.
class FakeNode {}
class FakeText extends FakeNode {
  constructor(text) { super(); this.data = text }
  get textContent() { return this.data }
}
class FakeElement extends FakeNode {
  constructor(tag) { super(); Object.assign(this, { tag, children: [], attrs: {}, dataset: {}, style: {}, listeners: {}, className: '' }) }
  setAttribute(name, value) { this.attrs[name] = value }
  addEventListener(name, fn) { (this.listeners[name] ??= []).push(fn) }
  append(...nodes) { this.children.push(...nodes) }
  get textContent() { return this.children.map(c => c.textContent).join('') }
  set textContent(text) { this.children = [new FakeText(String(text))] }
  find(key) {
    if (this.dataset.key === key) return this
    for (const c of this.children) { const hit = c instanceof FakeElement && c.find(key); if (hit) return hit }
    return null
  }
}
function withFakeDocument(fn) {
  const saved = { document: globalThis.document, Node: globalThis.Node }
  globalThis.document = { createElement: tag => new FakeElement(tag), createTextNode: text => new FakeText(text) }
  globalThis.Node = FakeNode
  try { return fn() } finally { Object.assign(globalThis, saved) }
}
const typeInto = (input, value) => input.listeners.input.forEach(fn => fn({ target: { value } }))

// The snapshot's idRule, as registry.ID_RE and epics.ID_RULE give it (tests/test_web.py checks these match).
const ID_RULE = { pattern: '^[a-z][a-z0-9_-]*$', text: 'ids are lower-case letters, digits, - or _, starting with a letter' }

function newFeatureBox(idRule) {
  return withFakeDocument(() => {
    const box = epicConfirm({ action: 'epic-new', parent: 'core', revisions: { registry: 'r', tasks: {}, epics: 'e' }, idRule })
    const yes = new FakeElement('button')
    const line = new FakeElement('strong')
    const fields = confirmFields(box, line, yes)
    return { box, yes, fields, id: fields.find('epic-id'), error: fields.find('epic-id-error') }
  })
}

test('EF05-C1: the id question states the rule, and a bad id shows it as an error with Confirm off, so nothing is sent', () => {
  const { box, yes, fields, id, error } = newFeatureBox(ID_RULE)
  assert.ok(fields.find('epic-id-rule').textContent.includes(ID_RULE.text))
  assert.equal(yes.disabled, true, 'an empty id is not sendable')
  assert.equal(error.hidden, true, 'no error before anything is typed')
  withFakeDocument(() => typeInto(id, 'My feature'))
  assert.equal(error.hidden, false)
  assert.equal(error.textContent, `Not a valid id: ${ID_RULE.text}`)
  assert.equal(yes.disabled, true)
  assert.equal(epicBlocked(box), true)
  assert.equal(epicIdError(ID_RULE, 'My feature'), ID_RULE.text)
  // Trimmed first: a trailing newline is not a different id, and a good id turns Confirm back on.
  withFakeDocument(() => typeInto(id, 'signup\n'))
  assert.equal(error.hidden, true)
  assert.equal(yes.disabled, false)
  assert.equal(epicBlocked(box), false)
  assert.equal(epicRequest(box).ref, 'core/signup')
})

test('EF05-C2: with no idRule in the snapshot the box asks as before and leaves the id to ws act', () => {
  const { box, yes, fields, id, error } = newFeatureBox(undefined)
  assert.equal(box.idRule, null)
  assert.equal(fields.find('epic-id-rule'), null)
  assert.ok(!fields.textContent.includes(ID_RULE.text))
  assert.equal(yes.disabled, false)
  withFakeDocument(() => typeInto(id, 'My feature'))
  assert.equal(error.hidden, true)
  assert.equal(yes.disabled, false)
  assert.equal(epicBlocked(box), false)
  assert.equal(epicIdError(undefined, 'My feature'), null)
  assert.equal(epicRequest(box).ref, 'core/My feature')
})

test('EF05-C3: an act answering two lines shows the first as the result and the second as a warning', async () => {
  const answer = 'epic core/login: epic-status planned\nwarning: core/login spec still has placeholders'
  const realFetch = globalThis.fetch
  globalThis.fetch = async () => ({ status: 200, json: async () => ({ line: answer }) })
  let result
  try {
    result = await actEpic({ action: 'epic-status', ref: 'core/login', status: 'planned', revisions: { registry: 'r', tasks: {}, epics: 'e' } })
  } finally {
    globalThis.fetch = realFetch
  }
  assert.deepEqual(actNotes(result), [
    { kind: 'good', text: 'epic core/login: epic-status planned' },
    { kind: 'warn', text: 'warning: core/login spec still has placeholders' },
  ])
  assert.deepEqual(actNotes({ line: 'one line\n' }), [{ kind: 'good', text: 'one line' }])
  assert.deepEqual(actNotes({ refused: 'no' }), [{ kind: 'bad', text: 'Refused: no' }])
})

test("EF05-C4: a feature implemented by one workstream reads 'Implemented by' once, then the workstream and its commit", () => {
  const implemented = feature('login', { implementedBy: [{ workstream: 'auth', commit: 'abc1234' }] })
  const snapshot = { epics: [{ ...epicsIndex[0], features: [implemented] }] }
  const render = ref => withFakeDocument(() => epicsView({ route: { screen: 'epics', ref }, snapshot, data: { spec: null }, askEpic() {} }))
  const count = text => text.split('Implemented by').length - 1
  const page = render('core/login')
  assert.equal(count(page.textContent), 1, page.textContent)
  const facts = page.children.find(c => c.tag === 'dl')
  const dd = facts.children[facts.children.findIndex(c => c.textContent === 'Implemented by') + 1]
  assert.equal(dd.textContent, 'auth (abc1234)')
  const tree = render(null)
  assert.equal(count(tree.textContent), 1, tree.textContent)
  assert.ok(tree.textContent.includes('Implemented by auth (abc1234)'), tree.textContent)
})
