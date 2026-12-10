// The epics index: the tree, and one epic's or feature's page with its spec. Every status, link
// and choice here is the snapshot's; the writes are the ones a row offers, and ws act decides.
import { getJsonOrNull, urls } from './api.js'
import { button, crumbs, dl, h, link, mono, pill, section } from './dom.js'
import { epicBlocked, epicCommitLine, epicDetail, epicIdError, epicLookup, epicRef, epicWrites, hrefs, statusKind } from './logic.js'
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

// "Implemented by" once, then each workstream and its commit. Under the page's own label, just the list.
function implementedLines(row, labelled = true) {
  if (!row.implementedBy?.length) return null
  const list = row.implementedBy.map((by, i) => [i > 0 && ', ', link(hrefs.lanes(by.workstream), by.workstream), by.commit && [' (', mono(by.commit), ')']])
  return labelled ? ['Implemented by ', list] : list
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
      ['Implemented by', implementedLines(row, false)],
      ['Created', row.created],
    ]),
    isEpic && row.features.length > 0 && section('Features', h('div', { class: 'rows' }, row.features.map(f => treeRow(f, f.ref, false)))),
    section('Spec', !spec || spec.text === null ? h('p', { class: 'dim' }, 'No spec file.') : h('article', { class: 'doc' }, markdown(spec.text))),
  )
}

// An epic box's inputs: an id, title and summary for a new epic or feature, or one of the row's
// offered choices. Typing changes only the commit line's text and the id's error, never the box.
// With the snapshot's id rule the id question says it, and an id it refuses shows it as an error
// and keeps Confirm off; ws act still judges whatever is sent.
export function confirmFields(box, line, yes) {
  const { epic, fields, idRule } = box
  const relabel = () => {
    line.textContent = epicCommitLine(epicRef(box), epic.action, epicDetail(box))
  }
  const input = (name, label, onTyped) =>
    h('p', null, h('label', null, h('span', null, `${label} `), h('input', { type: 'text', value: fields[name] ?? '', key: `epic-${name}`, oninput: event => {
      fields[name] = event.target.value
      relabel()
      onTyped?.()
    } })))
  if (epic.action === 'epic-new') {
    const error = h('p', { class: 'note bad', role: 'alert', key: 'epic-id-error' })
    const check = () => {
      const typed = (fields.id ?? '').trim()
      const wrong = typed ? epicIdError(idRule, typed) : null
      error.textContent = wrong ? `Not a valid id: ${wrong}` : ''
      error.hidden = !wrong
      yes.disabled = epicBlocked(box)
    }
    const question = epic.parent ? `Feature id, under ${epic.parent}` : 'Epic id'
    const fieldsBox = h(
      'div',
      null,
      input('id', question, check),
      idRule && h('p', { class: 'dim', key: 'epic-id-rule' }, idRule.text),
      error,
      input('title', 'Title'),
      input('summary', 'Summary'),
    )
    check()
    return fieldsBox
  }
  return h(
    'p',
    null,
    h('span', null, epic.field === 'status' ? `Status for ${epic.ref} ` : `Workstream to ${epic.action} ${epic.action === 'link' ? 'to' : 'from'} ${epic.ref} `),
    h('select', { key: `epic-${epic.field}`, onchange: event => {
      fields[epic.field] = event.target.value
      relabel()
    } }, epic.choices.map(choice => h('option', { value: choice, selected: choice === fields[epic.field] }, choice))),
  )
}

export function view(ctx) {
  return ctx.route.ref ? page(ctx, ctx.route.ref) : tree(ctx)
}
