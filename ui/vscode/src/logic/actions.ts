// Which writes a tree item offers, and what the confirm box says. The snapshot decides what is
// offered: a row's `actions` and a finding's `actions`. Nothing here holds act's status rule, and
// `ws act` still decides when the write runs.
import type { Revisions, Snapshot } from '../cli.ts'
import { type EpicRow, epicsOf, type FeatureRow } from './epics.ts'
import { DOC_NAMES, type DocName, type Finding, type Row } from './format.ts'
import { type Launch, LAUNCHES } from './launch.ts'

// The writes the extension can ask `ws act` for, in the order a menu shows them.
export const WRITES = ['pause', 'resume', 'sync', 'unclaim'] as const
export type Write = (typeof WRITES)[number]

const known = (action: string): action is Write => (WRITES as readonly string[]).includes(action)

function offered(found: string[]): Write[] {
  return WRITES.filter(w => found.includes(w))
}

// A workstream row's writes: the row's own `actions`, and any a finding offers for the whole row.
export function rowWrites(row: Row, health: Finding[]): Write[] {
  const fromFindings = health.flatMap(f => f.actions ?? [])
    .filter(a => a.workstream === row.id && !a.task).map(a => a.action)
  return offered([...(row.actions ?? []), ...fromFindings].filter(known))
}

// A task's writes: only what a finding offers for that task, `unclaim` on a stale claim today.
export function taskWrites(health: Finding[], ws: string, task: string): Write[] {
  return offered(health.flatMap(f => f.actions ?? []).filter(a => a.workstream === ws && a.task === task).map(a => a.action))
}

// The launches a row offers: the kinds its snapshot `launches` lists that the extension can start,
// in the order a menu shows them. A closed row's snapshot lists none.
export function launches(row: Row): Launch[] {
  const listed = (row.launches ?? []).map(l => l.kind)
  return LAUNCHES.filter(k => listed.includes(k))
}

// A tree item's contextValue: its kind, then `act:<write>` for each write offered, then
// `launch:<kind>` for each launch offered. The menus in package.json match these words, so a
// command shows only where it is offered.
export function contextValue(kind: string, writes: readonly string[] = [], offered: readonly string[] = []): string {
  return [kind, ...writes.map(w => `act:${w}`), ...offered.map(k => `launch:${k}`)].join(' ')
}

// The Open group's documents, each a command on a workstream item and in the linked views' titles.
// The path comes from the workstream's own snapshot (`paths`) when the command runs.
export const OPENS = DOC_NAMES
export const openCommandOf = (name: DocName) => `workstreams.open${name[0].toUpperCase()}${name.slice(1)}`

// What the linked views' title menus act on when no item is passed: the selected workstream's item
// and the selected task's item, as drawn. Their contextValues go into context keys, which the
// title menus match the same way the item menus match `viewItem`, so a title offers what the
// selected item would offer, and a write pins that item's revisions.
export type Picked<W, T> = { workstream?: W; task?: T }

export function pickedTarget<W, T>(action: string, picked: Picked<W, T>): W | T | undefined {
  return action === 'unclaim' ? picked.task : picked.workstream
}

export function commitLine(ws: string, action: string, task?: string): string {
  return `${ws}: ${action}${task ? ` ${task}` : ''}`
}

// Whether what the person saw is behind the latest snapshot the extension holds: the write will
// then be refused, and the box says so before they confirm.
export function moved(pinned: Revisions, latest: Revisions | undefined, ws: string): boolean {
  if (!latest) return false
  return latest.registry !== pinned.registry || latest.tasks[ws] !== pinned.tasks[ws]
}

export type ConfirmText = { message: string; detail: string }

// --- epic writes (plan T11: their own path, not in WRITES) ---------------------------------------

// The writes an epic or feature row can offer, in the order its menu shows them. Each is offered
// only when the row's snapshot list for it has something in it: `statusChoices` (empty for a done
// feature), `linkable` and `unlinkable`. The CLI fills those lists; nothing here decides them.
export const EPIC_WRITES = ['epic-status', 'link', 'unlink'] as const
export type EpicWrite = (typeof EPIC_WRITES)[number]
export type EpicOffers = { statusChoices?: string[]; linkable?: string[]; unlinkable?: string[] }

// What a quick pick offers for a write: exactly the row's own list, in its order.
export function epicChoices(row: EpicOffers, write: EpicWrite): string[] {
  const list = write === 'epic-status' ? row.statusChoices : write === 'link' ? row.linkable : row.unlinkable
  return [...(list ?? [])]
}

export function epicWrites(row: EpicOffers | undefined): EpicWrite[] {
  return row ? EPIC_WRITES.filter(w => epicChoices(row, w).length > 0) : []
}

// The epic (`views`) or feature (`views/epics`) row a ref names in a snapshot.
export function epicRowOf(snapshot: Snapshot | undefined, ref: string): EpicRow | FeatureRow | undefined {
  if (!snapshot) return undefined
  const epics = epicsOf(snapshot)
  const [epicId, featureId] = ref.split('/', 2)
  const epic = epics.find(e => e.id === epicId)
  if (!epic || featureId === undefined) return epic
  return epic.features.find(f => f.ref === ref)
}

// An epic or feature item's contextValue: its kind, then `epicact:<write>` for each write its row
// offers. The Epics view's menus match these words.
export function epicContextValue(kind: string, writes: readonly EpicWrite[]): string {
  return [kind, ...writes.map(w => `epicact:${w}`)].join(' ')
}

// The commands, one per write, and New Epic and New Feature, which the snapshot carries no offer
// for: `ws act` decides whether the id is free.
export const EPIC_COMMANDS = {
  'new-epic': 'workstreams.newEpic',
  'new-feature': 'workstreams.newFeature',
  'epic-status': 'workstreams.setEpicStatus',
  link: 'workstreams.linkWorkstream',
  unlink: 'workstreams.unlinkWorkstream',
} as const
export type EpicCommand = keyof typeof EPIC_COMMANDS

// The commit `ws act` makes, as act.epic_commit_message words it (without its "(ws act)").
export function epicCommitLine(ref: string, action: string, detail?: string): string {
  return `epic ${ref}: ${action}${detail ? ` ${detail}` : ''}`
}

// Whether the registry or the epics index moved past what the write pinned: act will refuse it.
export function epicMoved(pinned: Revisions, latest: Revisions | undefined): boolean {
  if (!latest) return false
  return latest.registry !== pinned.registry || (latest.epics ?? '') !== (pinned.epics ?? '')
}

export type EpicAsk = { action: 'epic-new' | EpicWrite; ref: string; workstream?: string; status?: string }

export function epicConfirmText(ask: EpicAsk, branch: string, behind: boolean): ConfirmText {
  const detail = ask.action === 'epic-status' ? ask.status : ask.workstream
  const lines = [`This commits "${epicCommitLine(ask.ref, ask.action, detail)}" on ${branch}.`]
  if (behind) lines.push('This has changed since the view drew it, so the write will be refused.')
  const message = ask.action === 'epic-new' ? `New ${ask.ref.includes('/') ? 'feature' : 'epic'} ${ask.ref}?`
    : ask.action === 'epic-status' ? `Set ${ask.ref} to ${String(ask.status)}?`
      : ask.action === 'link' ? `Link ${String(ask.workstream)} to ${ask.ref}?`
        : `Unlink ${String(ask.workstream)} from ${ask.ref}?`
  return { message, detail: lines.join('\n\n') }
}

// --- the id question and act's answer (plan R3, R4) ---------------------------------------------

// The snapshot's id rule: registry.ID_RE's pattern and the words parse_ref's refusal uses. A
// snapshot from an older `ws` has none, and then the id box asks as it always did.
export type IdRule = { pattern: string; text: string }

export function idRuleOf(snapshot: Snapshot | undefined): IdRule | undefined {
  const rule = snapshot?.idRule as Partial<IdRule> | undefined
  return rule && typeof rule.pattern === 'string' && typeof rule.text === 'string' ? { pattern: rule.pattern, text: rule.text } : undefined
}

export const ID_NEEDED = 'An id is needed.'

// The New Epic or New Feature id box: its prompt, with the rule in words, and the check on the
// trimmed answer (Python's `$` allows a trailing newline and JavaScript's doesn't, so trim first).
// `check` returns the message to show, or undefined for an id the box accepts. `ws act` still judges.
export function idAsk(rule: IdRule | undefined, parent?: string): { prompt: string; check(value: string): string | undefined } {
  const base = parent ? `Feature id (the ref is ${parent}/<id>)` : 'Epic id'
  const re = rule ? new RegExp(rule.pattern) : undefined
  return {
    prompt: rule ? `${base}: ${rule.text}` : base,
    check(value) {
      const id = value.trim()
      if (!id) return ID_NEEDED
      return re && rule && !re.test(id) ? rule.text : undefined
    },
  }
}

// What a finished act shows: a refusal as one error; a success's first line as information and any
// later lines (the placeholder warning after a move to planned or done) as one warning.
export type Said = { text: string; level: 'info' | 'warning' | 'error' }

export function actSaid(result: { line: string; refused: boolean }): Said[] {
  if (result.refused) return [{ text: result.line, level: 'error' }]
  const [first, ...rest] = result.line.split('\n')
  const warning = rest.map(l => l.trim()).filter(Boolean).join('\n')
  return warning ? [{ text: first, level: 'info' }, { text: warning, level: 'warning' }] : [{ text: first, level: 'info' }]
}

export function confirmText(ws: string, action: string, task: string | undefined, branch: string, behind: boolean): ConfirmText {
  const lines = [`This commits "${commitLine(ws, action, task)}" on ${branch}.`]
  if (behind) lines.push('This has changed since the tree drew it, so the write will be refused.')
  return { message: `${action[0].toUpperCase()}${action.slice(1)} ${task ?? ws}?`, detail: lines.join('\n\n') }
}
