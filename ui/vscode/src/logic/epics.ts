// The Epics view's tree: each epic, its features, and the workstreams linked to each, all as the
// root snapshot's `epics` gives them. The shown status, the spec path and Implemented by are the
// CLI's; nothing here works out a status. It never imports `vscode`, so `node --test` covers it.
import type { Snapshot } from '../cli.ts'
import type { Tip } from './registry.ts'

export type Implemented = { workstream: string; commit: string | null }

type Facts = {
  id: string
  title?: string
  summary?: string
  status: string | null
  storedStatus: string | null
  workstreams: string[]
  spec: string
  statusChoices: string[]
  linkable: string[]
  unlinkable: string[]
}
export type FeatureRow = Facts & { ref: string; implementedBy: Implemented[] }
export type EpicRow = Facts & { features: FeatureRow[] }

// `spec` is relative to `repoRoot`, which the root snapshot gives; `root` stands in without it.
export type EpicNode = {
  kind: 'epic'
  id: string
  root: string
  ref: string
  label: string
  description: string
  tip: Tip
  spec: string
  repoRoot: string
  children: EpicsNode[]
}
export type FeatureNode = Omit<EpicNode, 'kind'> & { kind: 'feature'; implementedBy: string[] }
export type LinkedNode = { kind: 'linked'; id: string; root: string; label: string; ref: string }
export type EpicsNode = EpicNode | FeatureNode | LinkedNode

export const EPICS_EMPTY = 'This project has no epics yet. `ws epic new <id>` adds one.'

export function epicsOf(snapshot: Snapshot): EpicRow[] {
  return (snapshot.epics as EpicRow[] | undefined) ?? []
}

// "Implemented by <ws> (<commit>)", or without the parenthesis when the close record has no commit.
export function implementedLine(by: Implemented): string {
  return `Implemented by ${by.workstream}${by.commit ? ` (${by.commit})` : ''}`
}

const shown = (row: Facts) => row.status ?? row.storedStatus ?? 'unknown'

function linked(root: string, ref: string, ids: string[]): LinkedNode[] {
  return ids.map(ws => ({ kind: 'linked', id: `linked:${root}:${ref}:${ws}`, root, label: ws, ref }))
}

function tipOf(row: Facts, ref: string, extra: string[] = []): Tip {
  const tip: Tip = [{ heading: row.title ?? ref, lines: [`${shown(row)}${row.storedStatus && row.storedStatus !== row.status ? ` (stored ${row.storedStatus})` : ''}`] }]
  if (row.summary) tip.push({ lines: [row.summary] })
  if (extra.length) tip.push({ lines: extra })
  tip.push({ heading: 'Spec', lines: [row.spec] })
  return tip
}

// One root's epics: an epic's children are its features, then the workstreams linked to the epic
// itself; a feature's children are the workstreams linked to it. A feature's description is its
// shown status, then each Implemented by line.
export function epicNodes(root: string, snapshot: Snapshot): EpicNode[] {
  const repoRoot = typeof snapshot.repoRoot === 'string' && snapshot.repoRoot ? snapshot.repoRoot : root
  return epicsOf(snapshot).map(epic => {
    const features: FeatureNode[] = epic.features.map(f => {
      const implementedBy = f.implementedBy.map(implementedLine)
      return {
        kind: 'feature', id: `feature:${root}:${f.ref}`, root, ref: f.ref,
        label: f.title ? `${f.id}: ${f.title}` : f.id,
        description: [shown(f), ...implementedBy].join(' · '),
        tip: tipOf(f, f.ref, implementedBy), spec: f.spec, repoRoot, implementedBy,
        children: linked(root, f.ref, f.workstreams),
      }
    })
    return {
      kind: 'epic', id: `epic:${root}:${epic.id}`, root, ref: epic.id,
      label: epic.title ? `${epic.id}: ${epic.title}` : epic.id,
      description: shown(epic), tip: tipOf(epic, epic.id), spec: epic.spec, repoRoot,
      children: [...features, ...linked(root, epic.id, epic.workstreams)],
    }
  })
}

// The whole view: one root's epics at the top, or one entry per root that has any when the
// window holds several. `empty` is the view's message when some root has a snapshot but none has
// an epic; with no snapshot at all the view's welcome says there is no project.
export type EpicsTree = { roots: { root: string; epics: EpicNode[] }[]; empty?: string }

export function epicsTree(roots: string[], snapshots: Record<string, Snapshot>): EpicsTree {
  const live = roots.filter(r => snapshots[r])
  const found = live.map(root => ({ root, epics: epicNodes(root, snapshots[root]) })).filter(r => r.epics.length)
  return found.length || !live.length ? { roots: found } : { roots: [], empty: EPICS_EMPTY }
}

// The file Open Spec opens: the row's repo-relative spec under its repo root.
export function specPath(node: EpicNode | FeatureNode): string {
  return `${node.repoRoot.replace(/\/+$/, '')}/${node.spec}`
}
