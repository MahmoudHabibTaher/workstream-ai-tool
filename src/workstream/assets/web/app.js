// The page: read the address, fetch what that screen draws, draw it, and fetch again when the
// server says something changed. A redraw only happens when what came back differs, so a live
// update can't take away someone's place on the page.
import { act, actEpic, getJson, urls } from './api.js'
import * as budget from './budget.js'
import * as doc from './doc.js'
import * as epics from './epics.js'
import { button, h, link, mono } from './dom.js'
import * as health from './health.js'
import * as lanes from './lanes.js'
import { commitLine, epicCommitLine, epicConfirm, epicDetail, epicRef, epicRequest, hrefs, parseRoute } from './logic.js'
import * as queue from './queue.js'
import * as registry from './registry.js'
import * as review from './review.js'
import { unseenCount } from './seen.js'
import * as task from './task.js'

const SCREENS = { registry, lanes, task, doc, queue, review, health, budget, epics }
const SAFETY_REFETCH_MS = 60_000

const state = {
  route: parseRoute(location.hash),
  snapshot: null,
  queue: null,
  data: {},
  error: null,
  flash: null, // { kind, text }: stays until replaced or dismissed
  confirm: null, // { ws, action, task, revisions } or epicConfirm's { epic, fields, revisions }: revisions are pinned when the box opens
  live: false,
  ui: {},
  drawn: '',
  overlayDrawn: '',
}

let sequence = 0

// --- what a screen gets -------------------------------------------------------------------

function context() {
  return {
    route: state.route,
    snapshot: state.snapshot,
    queue: state.queue,
    data: state.data,
    ui: state.ui,
    now: Date.now(),
    setUi(patch) {
      Object.assign(state.ui, patch)
      draw()
    },
    ask,
    askEpic,
    copy,
    go: href => {
      location.hash = href
    },
    redraw: draw,
    refetch: refresh,
    fetchInto,
  }
}

async function fetchInto(key, url) {
  state.ui[key] = await getJson(url)
  draw()
}

async function copy(text) {
  try {
    await navigator.clipboard.writeText(text)
    setFlash('good', `Copied: ${text}`)
  } catch {
    setFlash('warn', `Copy this yourself: ${text}`)
  }
}

function setFlash(kind, text) {
  state.flash = text ? { kind, text } : null
  drawFlash()
}

// What the person is looking at is what the write's guard must hold, so its hashes are taken now
// and kept, whatever a live update draws while the box is open.
function ask({ ws, action, task }) {
  state.confirm = { ws, action, task, revisions: drawnRevisions() }
  setFlash()
  drawOverlay()
}

// An epic write's box: { action, ref?, parent?, field?, choices? }, the choices from the row's offers.
function askEpic(write) {
  state.confirm = epicConfirm({ ...write, revisions: drawnRevisions() })
  setFlash()
  drawOverlay()
}

function drawnRevisions() {
  return state.data.ws?.revisions ?? state.snapshot.revisions
}

async function confirmWrite() {
  const box = state.confirm
  const { ws, action, task: id, revisions } = state.confirm
  state.confirm = null
  drawOverlay()
  try {
    const result = box.epic ? await actEpic({ ...epicRequest(box), revisions }) : await act({ action, ws, task: id, revisions })
    if (result.refused) setFlash('bad', `Refused: ${result.refused}`)
    else setFlash('good', result.line)
  } catch (err) {
    setFlash('bad', String(err.message ?? err))
  }
  await refresh()
}

// --- fetching -----------------------------------------------------------------------------

async function refresh() {
  const mine = ++sequence
  const route = state.route
  const screen = SCREENS[route.screen]
  const wanted = screen.fetches(route, state.ui)
  try {
    // A workstream's snapshot holds everything the whole one does, so a screen with one needs no other.
    // A screen asks for a url, or for a read of its own (a spec, whose 404 is an answer).
    const [snapshot, queueData, ...values] = await Promise.all([
      wanted.ws ? null : getJson(urls.snapshot()),
      getJson(urls.queue()),
      ...Object.values(wanted).map(want => (typeof want === 'function' ? want() : getJson(want))),
    ])
    if (mine !== sequence) return
    state.data = Object.fromEntries(Object.keys(wanted).map((key, i) => [key, values[i]]))
    state.snapshot = state.data.ws ?? snapshot
    state.queue = queueData
    state.error = null
  } catch (err) {
    if (mine !== sequence) return
    state.error = String(err.message ?? err)
  }
  draw()
}

// --- drawing ------------------------------------------------------------------------------

function draw(force) {
  drawTop()
  drawOverlay()
  const view = document.getElementById('view')
  const fingerprint = JSON.stringify([state.route, state.data, state.snapshot, state.queue, state.ui, state.error])
  if (fingerprint === state.drawn && force !== true) return
  state.drawn = fingerprint
  const scrolls = new Map([...view.querySelectorAll('[data-scroll-key]')].map(el => [el.dataset.scrollKey, el.scrollTop]))
  const focused = document.activeElement?.dataset?.key
  const y = window.scrollY
  view.replaceChildren(body())
  for (const el of view.querySelectorAll('[data-scroll-key]')) {
    const top = scrolls.get(el.dataset.scrollKey)
    if (top) el.scrollTop = top
  }
  if (focused) view.querySelector(`[data-key="${CSS.escape(focused)}"]`)?.focus()
  window.scrollTo(0, y)
}

function body() {
  if (state.error) {
    return h('div', { class: 'note bad' }, h('p', null, state.error), h('p', null, link(hrefs.registry(), 'Back to the workstreams')))
  }
  if (!state.snapshot) return h('p', { class: 'dim' }, 'Loading…')
  return SCREENS[state.route.screen].view(context())
}

function drawTop() {
  const top = document.getElementById('top')
  const snap = state.snapshot
  if (!snap) return
  const errors = snap.health.filter(f => f.level === 'error').length
  const warnings = snap.health.length - errors
  const unseen = state.queue ? unseenCount(snap.repoRoot, state.queue.tasks) : 0
  const screen = state.route.screen
  const on = names => (names.includes(screen) ? 'on' : null)
  const wrongBranch = snap.git.branch && snap.git.branch !== snap.integrationBranch
  top.replaceChildren(
    h(
      'div',
      { class: 'bar-inner' },
      h('a', { class: 'brand', href: hrefs.registry() }, 'Workstreams'),
      h(
        'nav',
        { class: 'main-nav', 'aria-label': 'Screens' },
        h('a', { href: hrefs.registry(), class: on(['registry', 'lanes', 'task', 'doc']) }, 'Queues'),
        h('a', { href: hrefs.queue(), class: on(['queue', 'review']) }, 'Review', unseen > 0 && h('span', { class: 'count' }, unseen)),
        h('a', { href: hrefs.health(), class: on(['health']) }, 'Health', errors > 0 ? h('span', { class: 'count bad' }, errors) : warnings > 0 && h('span', { class: 'count warn' }, warnings)),
        h('a', { href: hrefs.epics(), class: on(['epics']) }, 'Epics'),
        h('a', { href: hrefs.budget(), class: on(['budget']) }, 'Budget'),
      ),
      h(
        'div',
        { class: 'where' },
        mono(snap.repoRoot.split('/').pop(), { title: snap.repoRoot }),
        h('span', { class: wrongBranch ? 'branch warn-text' : 'branch dim' }, snap.git.branch ?? 'git unavailable'),
        h('span', { class: `live ${state.live ? 'up' : 'down'}`, title: state.live ? 'Updates as files change' : 'Lost the server; retrying' }, state.live ? 'Live' : 'Reconnecting…'),
      ),
    ),
  )
}

function drawFlash() {
  const flash = document.getElementById('flash')
  flash.replaceChildren(
    ...(state.flash
      ? [h('div', { class: `note ${state.flash.kind}` }, h('span', null, state.flash.text), button('Dismiss', () => setFlash(), { class: 'quiet' }))]
      : []),
  )
}

// Redrawn only when what it says changes: a live update mustn't swap the button under a click.
function drawOverlay() {
  const overlay = document.getElementById('overlay')
  const box = state.confirm
  if (!box) {
    overlay.replaceChildren()
    state.overlayDrawn = ''
    return
  }
  const latest = state.snapshot?.revisions
  const moved = Boolean(latest && (box.epic
    ? latest.registry !== box.revisions.registry || (latest.epics ?? '') !== (box.revisions.epics ?? '')
    : latest.registry !== box.revisions.registry || latest.tasks[box.ws] !== box.revisions.tasks[box.ws]))
  const drawn = JSON.stringify([box.ws, box.action, box.task, box.epic, moved])
  if (drawn === state.overlayDrawn) return
  state.overlayDrawn = drawn
  const yes = button('Confirm', confirmWrite, { class: 'primary', key: 'confirm-yes' })
  const line = h('strong', null, box.epic ? epicCommitLine(epicRef(box), box.epic.action, epicDetail(box)) : commitLine(box.ws, box.action, box.task))
  overlay.replaceChildren(
    h(
      'div',
      { class: 'scrim' },
      h(
        'div',
        { class: 'dialog', role: 'dialog', 'aria-modal': 'true', 'aria-label': 'Confirm this write' },
        h('h2', null, 'Confirm this write'),
        box.epic && epicFields(box, line),
        h('p', null, 'This commits ', line, ` on ${state.snapshot.integrationBranch}.`),
        moved && h('p', { class: 'note warn' }, 'This has changed since you opened this box, so the write will be refused.'),
        h('div', { class: 'toolbar' }, yes, button('Cancel', cancelConfirm, { key: 'confirm-no' })),
      ),
    ),
  )
  ;(overlay.querySelector('input, select') ?? yes).focus()
}

// An epic box's inputs: an id, title and summary for a new epic or feature, or one of the row's
// offered choices. Typing changes only the commit line's text, never the box.
function epicFields(box, line) {
  const { epic, fields } = box
  const relabel = () => {
    line.textContent = epicCommitLine(epicRef(box), epic.action, epicDetail(box))
  }
  const input = (name, label) =>
    h('p', null, h('label', null, h('span', null, `${label} `), h('input', { type: 'text', value: fields[name] ?? '', key: `epic-${name}`, oninput: event => {
      fields[name] = event.target.value
      relabel()
    } })))
  if (epic.action === 'epic-new') {
    return h('div', null, input('id', epic.parent ? `Feature id, under ${epic.parent}` : 'Epic id'), input('title', 'Title'), input('summary', 'Summary'))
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

function cancelConfirm() {
  state.confirm = null
  drawOverlay()
}

// --- events -------------------------------------------------------------------------------

function listen() {
  const events = new EventSource('/api/events')
  events.addEventListener('hello', () => {
    state.live = true
    refresh()
  })
  events.addEventListener('change', refresh)
  events.addEventListener('error', () => {
    state.live = false
    drawTop()
  })
}

window.addEventListener('hashchange', () => {
  const before = state.route
  state.route = parseRoute(location.hash)
  state.error = null
  // Moving between files of one review keeps the rest of the screen on show.
  if (!(before.screen === 'review' && state.route.screen === 'review' && before.task === state.route.task && before.ws === state.route.ws)) {
    state.data = {}
    window.scrollTo(0, 0)
    document.getElementById('view').replaceChildren(h('p', { class: 'dim' }, 'Loading…'))
  }
  state.drawn = ''
  refresh()
})

window.addEventListener('keydown', event => {
  if (event.key === 'Escape' && state.confirm) cancelConfirm()
  if (state.confirm || event.metaKey || event.ctrlKey || event.altKey) return
  SCREENS[state.route.screen].onKey?.(event, context())
})

setInterval(() => (state.live ? refresh() : undefined), SAFETY_REFETCH_MS)
// Ages on the page move on their own, so they get a redraw now and then, unless someone's selecting.
setInterval(() => {
  if (!state.confirm && !String(window.getSelection?.() ?? '')) draw(true)
}, SAFETY_REFETCH_MS)

listen()
refresh()
