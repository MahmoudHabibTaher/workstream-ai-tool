// The trees' context-menu commands, which the Health quick fixes call too. Pause, Resume, Sync and Unclaim ask first, then write through
// `ws act` against the revisions the item was drawn with. Run, Coordinate, Close and Abandon run
// the launch flow (launchFlow.ts), then hand its prompt to launch.ts. package.json shows each command only where the item's contextValue
// offers it, and the handler checks the item again, so a write the snapshot didn't offer never
// reaches act.
import * as vscode from 'vscode'

import { type Cli, runAct, runEpicAct } from './cli.ts'
import { launch, type Started } from './launch.ts'
import {
  actSaid, type ConfirmText, confirmText, EPIC_COMMANDS, type EpicCommand, epicChoices, epicConfirmText, epicMoved, epicRowOf, idAsk, idRuleOf, moved, openCommandOf, OPENS,
  type Picked, pickedTarget, type Write, WRITES,
} from './logic/actions.ts'
import type { DocName } from './logic/format.ts'
import { type Launch, LAUNCHES, needsReason, offerPrompt } from './logic/launch.ts'
import { type FlowUi, launchFlow } from './launchFlow.ts'
import { type FindingNode, offerOf } from './logic/health.ts'
import type { Store } from './logic/store.ts'
import type { EpicsViewNode } from './views/epics.ts'
import type { TaskNode } from './views/tasks.ts'
import type { WorkstreamNode } from './views/workstreams.ts'

// The questions a command asks. The integration test swaps these for answers, because a modal,
// an input box or a quick pick can't be answered from the extension API. `text` and `pick` return
// undefined when the person cancels; `pick` offers exactly `choices`. A box with `validate` takes
// only an answer it returns undefined for, and shows its message otherwise; `required` is the
// message for an empty answer when there is no `validate`.
export type TextAsk = { title: string; prompt: string; required?: string; validate?: (value: string) => string | undefined }
export type PickAsk = { title: string; placeholder: string; choices: string[] }
export type Ui = {
  confirm(text: ConfirmText): Promise<boolean>
  reason(ws: string): Promise<string | undefined>
  text(ask: TextAsk): Promise<string | undefined>
  pick(ask: PickAsk): Promise<string | undefined>
}

export const nativeUi: Ui = {
  async confirm(text) {
    const yes = 'Confirm'
    return (await vscode.window.showWarningMessage(text.message, { modal: true, detail: text.detail }, yes)) === yes
  },
  async reason(ws) {
    return vscode.window.showInputBox({
      title: `Abandon ${ws}`, prompt: 'Why is this workstream being abandoned? The prompt carries it.', ignoreFocusOut: true,
      validateInput: value => (value.trim() ? undefined : 'A reason is needed.'),
    })
  },
  async text(ask) {
    const required = ask.required
    return vscode.window.showInputBox({
      title: ask.title, prompt: ask.prompt, ignoreFocusOut: true,
      validateInput: ask.validate ?? (required ? value => (value.trim() ? undefined : required) : undefined),
    })
  },
  async pick(ask) {
    return vscode.window.showQuickPick(ask.choices, { title: ask.title, placeHolder: ask.placeholder, ignoreFocusOut: true })
  },
}

// `picked` is what a linked view's title menu acts on, since a title passes no item.
export type Recorder = {
  ui: Ui; asked: ConfirmText[]; launched: Started[]; say(text: string, error?: boolean | 'warning'): void
  picked(): Picked<WorkstreamNode, TaskNode>
  // The launch flow's questions, and where it keeps the last choices.
  flowUi: FlowUi; state: vscode.Memento
}

type Target = WorkstreamNode | TaskNode | FindingNode

// The workstream and task a write is for: the item's own, or a finding's offer for that write.
function targetOf(action: Write, node: Target): { ws: string; task?: string } | undefined {
  if (node.kind === 'finding') return offerOf(node.finding, action)
  return node.kind === 'workstream' ? { ws: node.row.id } : { ws: node.ws, task: node.task.id }
}

export const commandOf = (name: Write | Launch) => `workstreams.${name}`

const EPIC_TITLES: Record<EpicCommand, string> = {
  'new-epic': 'New Epic', 'new-feature': 'New Feature', 'epic-status': 'Set Status', link: 'Link Workstream', unlink: 'Unlink Workstream',
}

export function registerCommands(cli: Cli, store: Store, reload: () => Promise<void>, rec: Recorder): vscode.Disposable[] {
  // A refusal as an error; a success's first line as information and its later lines as a warning.
  const sayAct = (result: { line: string; refused: boolean }) => {
    for (const said of actSaid(result)) rec.say(said.text, said.level === 'info' ? false : said.level === 'error' ? true : 'warning')
  }

  const write = async (action: Write, item?: Target) => {
    const node = item ?? pickedTarget(action, rec.picked())
    const target = node && node.writes.includes(action) ? targetOf(action, node) : undefined
    if (!node || !target) return rec.say(`${action} isn't offered here.`, true)
    const { ws, task } = target
    // Pinned now, from the snapshot the item was drawn with: a reload while the box is open
    // changes the tree, not what this write expects.
    const pinned = node.revisions
    const latest = store.snapshots[node.root]
    const text = confirmText(ws, action, task, String(latest?.integrationBranch ?? 'the integration branch'), moved(pinned, latest?.revisions, ws))
    rec.asked.push(text)
    if (!(await rec.ui.confirm(text))) return
    sayAct(await runAct(cli, node.root, ws, { action, task }, pinned))
    await reload()
  }

  const start = async (kind: Launch, item?: Target) => {
    const node = item ?? rec.picked().workstream
    // The offer and its prompt come from the snapshot the item was drawn with.
    const offer = node?.kind === 'workstream' && node.launches.includes(kind) ? node.row.launches?.find(l => l.kind === kind) : undefined
    if (!node || node.kind !== 'workstream' || !offer) return rec.say(`${kind} isn't offered here.`, true)
    const ws = node.row.id
    let why: string | undefined
    if (needsReason(offer)) {
      why = (await rec.ui.reason(ws))?.trim()
      if (!why) return
    }
    const settled = await launchFlow({ cli, state: rec.state, ui: rec.flowUi, say: rec.say }, { kind, ws, root: node.root, prompt: offerPrompt(offer, why) })
    if (!settled) return
    const started = await launch({ title: settled.title, prompt: settled.prompt, root: node.root, argv: settled.argv }, [settled.target])
    rec.launched.push(started)
    rec.say(started.said)
  }

  // A document of the workstream's own snapshot, opened in an editor.
  const open = async (name: DocName, item?: Target) => {
    const node = item ?? rec.picked().workstream
    if (!node || node.kind !== 'workstream') return rec.say(`Open ${name} isn't offered here.`, true)
    const got = await store.workstream(node.root, node.row.id)
    if (got.error !== undefined) return rec.say(got.error, true)
    const path = got.value.paths?.[name]
    if (typeof path !== 'string') return rec.say(`${node.row.id} has no ${name} file.`, true)
    await vscode.commands.executeCommand('vscode.open', vscode.Uri.file(path))
  }

  // The Epics view's writes. Each pins the revisions of the snapshot the store holds when it opens,
  // and takes its choices from that same snapshot's row, so what is offered and what is pinned
  // agree; a row that no longer offers the write gets nothing. Cancelling any box runs nothing.
  const epicWrite = async (command: EpicCommand, item?: EpicsViewNode) => {
    const notOffered = () => rec.say(`${EPIC_TITLES[command]} isn't offered here.`, true)
    let root = item?.root
    if (!item && command === 'new-epic') {
      const live = store.roots.filter(r => store.snapshots[r])
      root = live.length > 1 ? await rec.ui.pick({ title: 'New Epic', placeholder: 'Which project?', choices: live }) : live[0]
      if (live.length > 1 && root === undefined) return
    }
    const snapshot = root ? store.snapshots[root] : undefined
    if (!root || !snapshot) return notOffered()
    const pinned = { ...snapshot.revisions, tasks: { ...snapshot.revisions.tasks } }
    let ask: { action: 'epic-new' | 'epic-status' | 'link' | 'unlink'; ref: string; workstream?: string; status?: string; title?: string; summary?: string }
    if (command === 'new-epic' || command === 'new-feature') {
      if (command === 'new-feature' && item?.kind !== 'epic') return notOffered()
      if (command === 'new-epic' && item && item.kind !== 'root') return notOffered()
      const parent = command === 'new-feature' && item?.kind === 'epic' ? item.ref : undefined
      const title = parent ? `New Feature under ${parent}` : 'New Epic'
      // The rule comes from the snapshot this write pinned; without one, any non-empty id is asked on.
      const idBox = idAsk(idRuleOf(snapshot), parent)
      const answer = await rec.ui.text({ title, prompt: idBox.prompt, validate: idBox.check })
      // The native box never returns an id its check refuses; a stubbed one may, and stops here too.
      if (answer === undefined || idBox.check(answer) !== undefined) return
      const id = answer.trim()
      const name = await rec.ui.text({ title, prompt: 'Title' })
      if (name === undefined) return
      const summary = await rec.ui.text({ title, prompt: 'One-line summary' })
      if (summary === undefined) return
      ask = { action: 'epic-new', ref: parent ? `${parent}/${id}` : id, title: name.trim(), summary: summary.trim() }
    } else {
      if (item?.kind !== 'epic' && item?.kind !== 'feature') return notOffered()
      const row = epicRowOf(snapshot, item.ref)
      const choices = row ? epicChoices(row, command) : []
      if (!choices.length) return notOffered()
      const picked = await rec.ui.pick({
        title: `${EPIC_TITLES[command]}: ${item.ref}`,
        placeholder: command === 'epic-status' ? 'Stored status' : `Workstream to ${command}`,
        choices,
      })
      if (picked === undefined) return
      ask = command === 'epic-status' ? { action: command, ref: item.ref, status: picked } : { action: command, ref: item.ref, workstream: picked }
    }
    const latest = store.snapshots[root]
    const text = epicConfirmText(ask, String(latest?.integrationBranch ?? 'the integration branch'), epicMoved(pinned, latest?.revisions))
    rec.asked.push(text)
    if (!(await rec.ui.confirm(text))) return
    sayAct(await runEpicAct(cli, root, ask, pinned))
    await reload()
  }

  return [
    ...(Object.keys(EPIC_COMMANDS) as EpicCommand[]).map(command =>
      vscode.commands.registerCommand(EPIC_COMMANDS[command], (node?: EpicsViewNode) => epicWrite(command, node))),
    ...OPENS.map(name => vscode.commands.registerCommand(openCommandOf(name), (node?: Target) => open(name, node))),
    ...WRITES.map(action => vscode.commands.registerCommand(commandOf(action), (node?: Target) => write(action, node))),
    ...LAUNCHES.map(kind => vscode.commands.registerCommand(commandOf(kind), (node?: Target) => start(kind, node))),
  ]
}
