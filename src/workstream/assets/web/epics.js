// The epics index: the tree, and one epic's or feature's page with its spec. Every status, link
// and choice here is the snapshot's; the writes are the ones a row offers, and ws act decides.
import { getJsonOrNull, urls } from './api.js'
import { button, crumbs, dl, h, link, mono, pill, section } from './dom.js'
import { epicLookup, epicWrites, hrefs, statusKind } from './logic.js'
import { markdown } from './mdview.js'

export const fetches = route => (route.ref ? { spec: () => getJsonOrNull(urls.spec(route.ref)) } : {})

const WRITE_LABELS = { 'epic-status': 'Set status', link: 'Link a workstream', unlink: 'Unlink a workstream' }

function statusPills(row) {
  return [
    pill(row.status ?? 'no status', statusKind(row.status)),
    row.storedStatus && row.storedStatus !== row.status && h('span', { class: 'dim' }, `stored ${row.storedStatus}`),
  ]
}

function workstreamLinks(ids) {
  if (!ids?.length) return null
  return ids.map((id, i) => [i > 0 && ', ', link(hrefs.lanes(id), id)])
}

function implementedLines(row) {
  if (!row.implementedBy?.length) return null
  return row.implementedBy.map((by, i) => [i > 0 && ', ', 'Implemented by ', link(hrefs.lanes(by.workstream), by.workstream), by.commit && [' (', mono(by.commit), ')']])
}

function treeRow(row, ref, child) {
  return h(
    'div',
    { class: child ? 'row card depth-1' : 'row card', key: `epic:${ref}` },
    h(
      'div',
      { class: 'row-main' },
      h('div', { class: 'row-head' }, h('a', { href: hrefs.epics(ref) }, h('strong', null, row.title || row.id)), ...statusPills(row)),
      row.summary && h('p', { class: 'dim clamp' }, row.summary),
      h('div', { class: 'row-meta dim' }, mono(ref), row.workstreams?.length > 0 && h('span', null, 'Linked: ', workstreamLinks(row.workstreams))),
      implementedLines(row) && h('p', { class: 'dim' }, implementedLines(row)),
    ),
  )
}

function tree(ctx) {
  const epics = ctx.snapshot.epics ?? []
  return h(
    'div',
    null,
    h('div', { class: 'title-row' }, h('h1', null, 'Epics'), button('New epic', () => ctx.askEpic({ action: 'epic-new' }), { key: 'epic-new' })),
    epics.length === 0 && h('p', { class: 'dim' }, 'No epics yet.'),
    h('div', { class: 'rows' }, epics.map(epic => [treeRow(epic, epic.id, false), epic.features.map(f => treeRow(f, f.ref, true))])),
  )
}

function writes(ctx, row, ref, isEpic) {
  const offered = epicWrites(row)
  return h(
    'div',
    { class: 'toolbar' },
    offered.map(write => button(WRITE_LABELS[write.action], () => ctx.askEpic({ action: write.action, ref, field: write.field, choices: write.choices }), { key: `${write.action}:${ref}` })),
    isEpic && button('New feature', () => ctx.askEpic({ action: 'epic-new', parent: ref }), { key: `epic-new:${ref}` }),
  )
}

function page(ctx, ref) {
  const found = epicLookup(ctx.snapshot.epics ?? [], ref)
  const back = ['Epics', hrefs.epics()]
  if (found.notFound) return h('div', null, crumbs(back, [ref]), h('p', { class: 'note warn' }, found.notFound))
  const { epic, row } = found
  const isEpic = row === epic
  const spec = ctx.data.spec
  return h(
    'div',
    null,
    isEpic ? crumbs(back, [epic.id]) : crumbs(back, [epic.id, hrefs.epics(epic.id)], [row.id]),
    h('div', { class: 'title-row' }, h('h1', null, row.title || row.id), ...statusPills(row)),
    row.summary && h('p', { class: 'dim' }, row.summary),
    writes(ctx, row, ref, isEpic),
    dl([
      ['Ref', mono(ref)],
      ['Spec', row.spec && mono(row.spec)],
      ['Linked', workstreamLinks(row.workstreams)],
      ['Implemented by', implementedLines(row)],
      ['Created', row.created],
    ]),
    isEpic && row.features.length > 0 && section('Features', h('div', { class: 'rows' }, row.features.map(f => treeRow(f, f.ref, false)))),
    section('Spec', !spec || spec.text === null ? h('p', { class: 'dim' }, 'No spec file.') : h('article', { class: 'doc' }, markdown(spec.text))),
  )
}

export function view(ctx) {
  return ctx.route.ref ? page(ctx, ctx.route.ref) : tree(ctx)
}
