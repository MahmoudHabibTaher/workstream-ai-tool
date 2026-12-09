import assert from 'node:assert/strict'
import { test } from 'node:test'

import type { Snapshot } from '../../src/cli.ts'
import { EPICS_EMPTY, type EpicRow, epicNodes, epicsTree, type FeatureNode, type FeatureRow, implementedLine, specPath } from '../../src/logic/epics.ts'

const base = { snapshotVersion: 1, revisions: { registry: 'r', tasks: {} }, repoRoot: '/p' }
const offers = { statusChoices: [], linkable: [], unlinkable: [] }
const feature = (id: string, fields: Partial<FeatureRow>): FeatureRow => ({
  id, ref: `views/${id}`, status: 'planned', storedStatus: 'planned', workstreams: [], spec: `epics/views/${id}.md`,
  implementedBy: [], ...offers, ...fields,
})
const EPIC: EpicRow = {
  id: 'views', title: 'Views', status: 'active', storedStatus: 'planned', workstreams: ['umbrella'], spec: 'epics/views/EPIC.md', ...offers,
  features: [
    feature('epics', { title: 'Epic tree', status: 'active', workstreams: ['alpha', 'beta'] }),
    feature('graph', { status: 'done', storedStatus: 'done', workstreams: ['gamma'], implementedBy: [{ workstream: 'gamma', commit: 'abc1234' }] }),
  ],
}
const SNAP: Snapshot = { ...base, epics: [EPIC] }

test('C1: one epic with two features, each labelled with its shown status, with its linked workstreams under it', () => {
  const nodes = epicNodes('/p', SNAP)
  assert.equal(nodes.length, 1)
  const [epic] = nodes
  assert.equal(epic.kind, 'epic')
  assert.equal(epic.label, 'views: Views')
  assert.equal(epic.description, 'active')
  const features = epic.children.filter((c): c is FeatureNode => c.kind === 'feature')
  assert.equal(features.length, 2)
  assert.deepEqual(features.map(f => [f.label, f.description.split(' · ')[0]]), [['epics: Epic tree', 'active'], ['graph', 'done']])
  // The shown status is the snapshot's `status`, not the stored one.
  assert.equal(epicNodes('/p', { ...base, epics: [{ ...EPIC, status: 'proposed' }] })[0].description, 'proposed')
  assert.deepEqual(features.map(f => f.children.map(c => [c.kind, c.label])), [[['linked', 'alpha'], ['linked', 'beta']], [['linked', 'gamma']]])
  // The epic's own links follow its features.
  assert.deepEqual(epic.children.slice(2).map(c => [c.kind, c.label]), [['linked', 'umbrella']])
  // Open Spec's path is the row's spec under the snapshot's repo root.
  assert.equal(specPath(epic), '/p/epics/views/EPIC.md')
  assert.equal(specPath(features[1]), '/p/epics/views/graph.md')
  assert.deepEqual(epicsTree(['/p'], { '/p': SNAP }), { roots: [{ root: '/p', epics: nodes }] })
})

test("C2: a done feature's item shows Implemented by <ws> (<commit>)", () => {
  const graph = epicNodes('/p', SNAP)[0].children.find(c => c.kind === 'feature' && c.ref === 'views/graph') as FeatureNode
  assert.equal(graph.description, 'done · Implemented by gamma (abc1234)')
  assert.deepEqual(graph.implementedBy, ['Implemented by gamma (abc1234)'])
  assert.ok(graph.tip.some(s => s.lines.includes('Implemented by gamma (abc1234)')))
  const open = epicNodes('/p', SNAP)[0].children[0] as FeatureNode
  assert.equal(open.description, 'active')
  assert.equal(implementedLine({ workstream: 'old', commit: null }), 'Implemented by old')
})

test('C3: a snapshot with no epics gives the empty-state message and no nodes', () => {
  const empty: Snapshot = { ...base, epics: [] }
  assert.deepEqual(epicNodes('/p', empty), [])
  assert.deepEqual(epicsTree(['/p'], { '/p': empty }), { roots: [], empty: EPICS_EMPTY })
  assert.match(EPICS_EMPTY, /no epics/)
  // No snapshot at all is the no-project welcome's case, not this message.
  assert.deepEqual(epicsTree(['/p'], {}), { roots: [] })
})
