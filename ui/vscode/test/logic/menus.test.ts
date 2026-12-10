// The menus package.json contributes, read as VS Code would: each `when` clause is evaluated
// against an item's contextValue (built by the same code the trees use) or the linked views'
// context keys. A menu item shows only where the snapshot offers it. Both runners start in the
// package's folder, so package.json is read from there.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { test } from 'node:test'

import type { Snapshot } from '../../src/cli.ts'
import {
  actSaid, contextValue, EPIC_COMMANDS, epicChoices, epicContextValue, epicRowOf, epicWrites, ID_NEEDED, idAsk, idRuleOf, openCommandOf, OPENS, pickedTarget,
} from '../../src/logic/actions.ts'
import { epicNodes, type FeatureNode } from '../../src/logic/epics.ts'
import { listRows, taskLanes } from '../../src/logic/detail.ts'
import type { WsSnapshot } from '../../src/logic/registry.ts'

type Entry = { command: string; when: string; group: string }
const pkg = JSON.parse(readFileSync(join(process.cwd(), 'package.json'), 'utf8')) as {
  contributes: { menus: Record<string, Entry[]>; commands: { command: string }[]; viewsWelcome: { view: string; when?: string }[]; views: { workstreams: { id: string }[] } }
}
const menus = pkg.contributes.menus

// A when clause of `&&`-joined terms: `key`, `!key`, `key == value` and `key =~ /re/`.
function holds(when: string, keys: Record<string, string | boolean>): boolean {
  return when.split(' && ').every(term => {
    let m = /^(\S+) =~ \/(.*)\/$/.exec(term)
    if (m) return new RegExp(m[2]).test(String(keys[m[1]] ?? ''))
    m = /^(\S+) == (\S+)$/.exec(term)
    if (m) return String(keys[m[1]] ?? '') === m[2]
    if (term.startsWith('!')) return !keys[term.slice(1)]
    return Boolean(keys[term])
  })
}

const shown = (menu: string, keys: Record<string, string | boolean>) =>
  menus[menu].filter(e => holds(e.when, keys)).map(e => e.command.replace('workstreams.', ''))
const item = (view: string, viewItem: string) => shown('view/item/context', { view: `workstreams.${view}`, viewItem })

const revisions = { registry: 'r1', tasks: { alpha: 't1', beta: 't2', gamma: 't3' } }
const stale = { level: 'warning', workstream: 'alpha', task: 'A-1', actions: [{ action: 'unclaim', workstream: 'alpha', task: 'A-1' }] }
const offers = (id: string, kinds: string[]) => kinds.map(kind => ({ kind, prompt: `${kind} ${id}.`, ...(kind === 'abandon' ? { ask: 'reason' } : {}) }))
const snapshot = {
  revisions,
  registry: [
    { id: 'alpha', status: 'active', actions: ['pause'], launches: offers('alpha', ['run', 'coordinate', 'close', 'abandon']) },
    // An open row offers only the launches its snapshot lists.
    { id: 'beta', status: 'paused', actions: ['resume', 'sync'], launches: offers('beta', ['coordinate', 'abandon']) },
    { id: 'gamma', status: 'done', actions: [], launches: [] },
  ],
  health: [stale],
} as unknown as Snapshot
const wsSnapshot = {
  revisions,
  tasks: [
    { id: 'A-1', phase: 1, priority: 1, status: 'in-progress', blockedBy: [], startedAt: '2026-11-01T00:00:00Z' },
    { id: 'A-2', phase: 1, priority: 2, status: 'todo', blockedBy: [] },
  ],
  health: [stale],
} as unknown as WsSnapshot

const rows = Object.fromEntries(listRows('/p', snapshot, true).map(r => [r.row.id, r]))
const rowItem = (id: string) => contextValue('workstream', rows[id].writes, rows[id].launches)
const tasks = taskLanes('/p', 'alpha', wsSnapshot, Date.parse('2026-11-03T00:00:00Z')).flatMap(l => l.tasks)
const taskItem = (id: string) => {
  const t = tasks.find(r => r.task.id === id)
  assert.ok(t)
  return contextValue('task', t.writes)
}
const opens = OPENS.map(name => openCommandOf(name).replace('workstreams.', ''))

test('a workstream item shows its own writes, the launches its snapshot lists, and the documents', () => {
  assert.deepEqual(item('list', rowItem('alpha')), ['run', 'coordinate', 'close', 'abandon', 'pause', ...opens])
  assert.deepEqual(item('list', rowItem('beta')), ['coordinate', 'abandon', 'resume', 'sync', ...opens])
  // A closed row offers no write and no launch; its documents still open.
  assert.deepEqual(item('list', rowItem('gamma')), opens)
})

test('a task item shows Unclaim only where a finding offers it', () => {
  assert.deepEqual(item('tasks', taskItem('A-1')), ['unclaim'])
  assert.deepEqual(item('tasks', taskItem('A-2')), [])
  assert.deepEqual(item('health', 'finding act:unclaim'), ['unclaim'])
  assert.deepEqual(item('health', 'finding'), [])
  // The same words in a view the write menus don't name show nothing (D009).
  assert.deepEqual(item('graph', 'graphTask'), [])
  assert.deepEqual(item('task', taskItem('A-1')), [])
})

test('a review file and the evidence show their Open entries, nothing else does', () => {
  assert.deepEqual(item('review', 'file'), ['openReviewFile'])
  assert.deepEqual(item('review', 'evidence'), ['openEvidence'])
  assert.deepEqual(item('review', 'entry'), [])
  assert.deepEqual(item('list', 'message'), [])
  assert.deepEqual(item('list', 'root'), [])
})

test('the linked views\' titles offer what the selected items offer', () => {
  for (const view of ['tasks', 'task', 'graph', 'overview']) {
    const title = (selectedItem: string, selectedTaskItem: string) =>
      shown('view/title', { view: `workstreams.${view}`, 'workstreams.selectedItem': selectedItem, 'workstreams.selectedTaskItem': selectedTaskItem })
    assert.deepEqual(title(rowItem('alpha'), taskItem('A-1')),
      ['refresh', 'run', 'coordinate', 'close', 'abandon', 'pause', 'unclaim', ...opens], view)
    assert.deepEqual(title(rowItem('alpha'), taskItem('A-2')), ['refresh', 'run', 'coordinate', 'close', 'abandon', 'pause', ...opens], view)
    assert.deepEqual(title(rowItem('beta'), ''), ['refresh', 'coordinate', 'abandon', 'resume', 'sync', ...opens], view)
    assert.deepEqual(title(rowItem('gamma'), ''), ['refresh', ...opens], view)
    // Nothing drawn for the selection: Refresh only.
    assert.deepEqual(title('', ''), ['refresh'], view)
  }
  // The other views' titles never act on the selection.
  for (const view of ['list', 'review', 'health', 'budget']) {
    const got = shown('view/title', { view: `workstreams.${view}`, 'workstreams.selectedItem': rowItem('alpha'), 'workstreams.selectedTaskItem': taskItem('A-1') })
    assert.deepEqual(got.filter(c => c !== 'showDone' && c !== 'hideDone'), ['refresh'], view)
  }
})

test('a title write goes to the picked item, which carries the drawn revisions', () => {
  const picked = { workstream: rows.alpha, task: tasks[0] }
  assert.equal(pickedTarget('pause', picked), rows.alpha)
  assert.equal(pickedTarget('unclaim', picked), tasks[0])
  assert.deepEqual(rows.alpha.revisions, revisions)
  assert.deepEqual(tasks[0].revisions, revisions)
  assert.equal(pickedTarget('unclaim', { workstream: rows.alpha }), undefined)
})

test('the menus group Run, Workstream, Task, Open and Epic, and every command exists and stays out of the palette', () => {
  const known = new Set(pkg.contributes.commands.map(c => c.command))
  const hidden = new Set(menus.commandPalette.filter(e => e.when === 'false').map(e => e.command))
  const entry = (command: string) => command as (typeof EPIC_COMMANDS)[keyof typeof EPIC_COMMANDS]
  const group = (command: string) => {
    const n = command.replace('workstreams.', '')
    if (['run', 'coordinate', 'close', 'abandon'].includes(n)) return '1_run'
    if (['pause', 'resume', 'sync'].includes(n)) return '2_workstream'
    if (n === 'unclaim') return '3_task'
    if (Object.values(EPIC_COMMANDS).includes(entry(command))) return '5_epic'
    return '4_open'
  }
  for (const entry of [...menus['view/item/context'], ...menus['view/title']]) {
    assert.ok(known.has(entry.command), entry.command)
    if (entry.command === 'workstreams.refresh' || entry.command.endsWith('Done')) continue
    assert.ok(hidden.has(entry.command), entry.command)
    assert.equal(entry.group.split('@')[0], group(entry.command), entry.command)
  }
})

test('every view has a welcome', () => {
  const welcomed = new Set(pkg.contributes.viewsWelcome.map(w => w.view))
  assert.deepEqual(pkg.contributes.views.workstreams.map(v => v.id).filter(id => !welcomed.has(id)), [])
})

// epic_views EV-07: the Epics view's items, as views/epics.ts draws them from a snapshot.
const epicOffers = { statusChoices: ['planned', 'dropped'], linkable: [], unlinkable: [] }
const epicSnapshot = {
  snapshotVersion: 1, revisions: { registry: 'r', tasks: {}, epics: 'e' }, repoRoot: '/p',
  epics: [{
    id: 'views', title: 'Views', status: 'active', storedStatus: 'proposed', workstreams: ['alpha'], spec: 'epics/views/EPIC.md',
    statusChoices: ['planned', 'dropped'], linkable: ['beta'], unlinkable: ['alpha'],
    features: [
      { id: 'open', ref: 'views/open', status: 'active', storedStatus: 'planned', workstreams: ['alpha'], spec: 'epics/views/open.md', implementedBy: [],
        statusChoices: ['proposed', 'dropped'], linkable: ['beta'], unlinkable: ['alpha'] },
      { id: 'shut', ref: 'views/shut', status: 'done', storedStatus: 'done', workstreams: ['gamma'], spec: 'epics/views/shut.md',
        implementedBy: [{ workstream: 'gamma', commit: 'abc1234' }], ...epicOffers, statusChoices: [] },
    ],
  }],
} as unknown as Snapshot
const epicItem = (node: { kind: string; ref: string }) => epicContextValue(node.kind, epicWrites(epicRowOf(epicSnapshot, node.ref)))

test('C1: an epic or feature item offers only the epic writes its row allows, and a done feature no Set Status', () => {
  const [epic] = epicNodes('/p', epicSnapshot)
  const [open, shut] = epic.children.filter((c): c is FeatureNode => c.kind === 'feature')
  assert.equal(epicItem(epic), 'epic epicact:epic-status epicact:link epicact:unlink')
  assert.deepEqual(item('epics', epicItem(epic)), ['openSpec', 'newFeature', 'setEpicStatus', 'linkWorkstream', 'unlinkWorkstream'])
  assert.deepEqual(item('epics', epicItem(open)), ['openSpec', 'setEpicStatus', 'linkWorkstream', 'unlinkWorkstream'])
  // The done feature's lists are all empty (its statusChoices is), so it offers no epic write;
  // one with only an unlinkable workstream offers Unlink alone.
  assert.equal(epicItem(shut), 'feature')
  assert.deepEqual(item('epics', epicItem(shut)), ['openSpec'])
  const unlinkOnly = epicContextValue('feature', epicWrites({ statusChoices: [], linkable: [], unlinkable: ['gamma'] }))
  assert.deepEqual(item('epics', unlinkOnly), ['openSpec', 'unlinkWorkstream'])
  // A pick holds exactly the row's list.
  const row = epicRowOf(epicSnapshot, 'views/open')
  assert.ok(row)
  assert.deepEqual(epicChoices(row, 'epic-status'), ['proposed', 'dropped'])
  assert.deepEqual(epicChoices(row, 'link'), ['beta'])
  assert.deepEqual(epicChoices(row, 'unlink'), ['alpha'])
  assert.equal(epicRowOf(epicSnapshot, 'views/missing'), undefined)
  // A linked workstream offers nothing, a root offers New Epic, and the view's title offers New
  // Epic only with a project open; the writes stay out of every other view.
  assert.deepEqual(item('epics', 'linked'), [])
  assert.deepEqual(item('epics', 'root'), ['newEpic'])
  assert.deepEqual(item('list', epicItem(epic)), [])
  assert.deepEqual(shown('view/title', { view: 'workstreams.epics', 'workstreams.hasProject': true }), ['refresh', 'newEpic'])
  assert.deepEqual(shown('view/title', { view: 'workstreams.epics', 'workstreams.hasProject': false }), ['refresh'])
})

// epic_followups EF-06: the id box states and checks the snapshot's rule, and a successful act's
// later lines are a warning. The rule here is what `ws snapshot` writes (registry.ID_RE, epics.ID_RULE).
const RULE = { pattern: '^[a-z][a-z0-9_-]*$', text: 'ids are lower-case letters, digits, - or _, starting with a letter' }
const ruled = { snapshotVersion: 1, revisions, idRule: RULE } as Snapshot

test('EF06-C1: the id box prompts with the rule and shows it for a bad id', () => {
  const rule = idRuleOf(ruled)
  assert.deepEqual(rule, RULE)
  const box = idAsk(rule, 'views')
  assert.equal(box.prompt, `Feature id (the ref is views/<id>): ${RULE.text}`)
  assert.equal(idAsk(rule).prompt, `Epic id: ${RULE.text}`)
  assert.equal(box.check('My feature'), RULE.text)
  assert.equal(box.check('1st'), RULE.text)
  assert.equal(box.check('a.b'), RULE.text)
  // The answer is trimmed before the check, as act's id is.
  assert.equal(box.check('  new-thing_2\n'), undefined)
  assert.equal(box.check('   '), ID_NEEDED)
})

test('EF06-C2: without an idRule the box takes any non-empty id, as before', () => {
  const old = { snapshotVersion: 1, revisions } as Snapshot
  assert.equal(idRuleOf(old), undefined)
  assert.equal(idRuleOf({ ...old, idRule: { pattern: 1 } } as Snapshot), undefined)
  const box = idAsk(idRuleOf(old), 'views')
  assert.equal(box.prompt, 'Feature id (the ref is views/<id>)')
  assert.equal(idAsk(undefined).prompt, 'Epic id')
  assert.equal(box.check('My feature'), undefined)
  assert.equal(box.check(''), ID_NEEDED)
  assert.equal(box.check(' \t'), ID_NEEDED)
})

test('EF06-C3: an act answering two lines shows the first as information and the second as a warning', () => {
  const two = 'committed abc123: epic views/x: epic-status planned\nwarning: epics/views/x.md still has 3 template placeholder(s)'
  assert.deepEqual(actSaid({ line: two, refused: false }), [
    { text: 'committed abc123: epic views/x: epic-status planned', level: 'info' },
    { text: 'warning: epics/views/x.md still has 3 template placeholder(s)', level: 'warning' },
  ])
  assert.deepEqual(actSaid({ line: 'committed abc123: alpha: pause', refused: false }), [{ text: 'committed abc123: alpha: pause', level: 'info' }])
  // A refusal stays one error, whatever its lines.
  assert.deepEqual(actSaid({ line: 'refused: stale view\nmore', refused: true }), [{ text: 'refused: stale view\nmore', level: 'error' }])
})
