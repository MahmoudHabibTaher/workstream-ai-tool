// The Epics view: each epic, its features and the workstreams linked to each, from the root
// snapshot's `epics` (plan D-VIEWS). It arranges what the store holds; logic/epics.ts builds the
// nodes and the empty-state message, and Open Spec opens a row's spec path with `vscode.open`.
import * as vscode from 'vscode'

import { epicContextValue, epicRowOf, epicWrites } from '../logic/actions.ts'
import { type EpicNode, type EpicsNode, epicsTree, type FeatureNode, specPath } from '../logic/epics.ts'
import type { Store } from '../logic/store.ts'
import { tooltip } from '../markdown.ts'

export const EPICS_VIEW = 'workstreams.epics'
export const OPEN_SPEC = 'workstreams.openSpec'

type RootNode = { kind: 'root'; id: string; root: string; epics: EpicNode[] }
export type EpicsViewNode = EpicsNode | RootNode

const ICONS: Record<string, string> = {
  proposed: 'lightbulb', planned: 'circle-outline', active: 'play-circle', done: 'pass', dropped: 'circle-slash',
}

export class EpicsTree implements vscode.TreeDataProvider<EpicsViewNode> {
  private emitter = new vscode.EventEmitter<EpicsViewNode | undefined>()
  readonly onDidChangeTreeData = this.emitter.event

  private store: Store

  constructor(store: Store) {
    this.store = store
    store.onChange(() => this.emitter.fire(undefined))
  }

  // The view's empty-state message, or undefined while there is something (or no project) to draw.
  message(): string | undefined {
    return epicsTree(this.store.roots, this.store.snapshots).empty
  }

  getTreeItem(node: EpicsViewNode): vscode.TreeItem {
    switch (node.kind) {
      case 'root': {
        const item = new vscode.TreeItem(node.root, vscode.TreeItemCollapsibleState.Expanded)
        item.id = node.id
        item.contextValue = 'root'
        return item
      }
      case 'linked': {
        const item = new vscode.TreeItem(node.label)
        item.id = node.id
        item.iconPath = new vscode.ThemeIcon('git-branch')
        item.contextValue = 'linked'
        return item
      }
      case 'epic':
      case 'feature': {
        const state = node.children.length ? vscode.TreeItemCollapsibleState.Expanded : vscode.TreeItemCollapsibleState.None
        const item = new vscode.TreeItem(node.label, state)
        item.id = node.id
        item.description = node.description
        item.tooltip = tooltip(node.tip)
        const status = node.description.split(' · ')[0]
        item.iconPath = new vscode.ThemeIcon(node.kind === 'epic' ? 'milestone' : (ICONS[status] ?? 'circle-outline'))
        // The `epicact:<write>` words come from the row's own lists in the snapshot it was drawn from.
        item.contextValue = epicContextValue(node.kind, epicWrites(epicRowOf(this.store.snapshots[node.root], node.ref)))
        return item
      }
    }
  }

  getChildren(node?: EpicsViewNode): EpicsViewNode[] {
    if (!node) {
      const tree = epicsTree(this.store.roots, this.store.snapshots)
      if (tree.roots.length === 1) return tree.roots[0].epics
      return tree.roots.map(r => ({ kind: 'root', id: `epics-root:${r.root}`, root: r.root, epics: r.epics }))
    }
    if (node.kind === 'root') return node.epics
    return node.kind === 'linked' ? [] : node.children
  }
}

// Opens the epic's or feature's spec file in an editor and returns its URI.
export async function openSpec(node: EpicNode | FeatureNode): Promise<vscode.Uri> {
  const uri = vscode.Uri.file(specPath(node))
  await vscode.commands.executeCommand('vscode.open', uri)
  return uri
}
