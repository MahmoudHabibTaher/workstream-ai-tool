// The epics screens: the tree, one epic's or feature's page, a choice screen and the confirm.
// Every fact and every choice is the snapshot's; ws act decides what it accepts (scope rule).
import type { Epic, EpicConfirm, EpicPick, Feature, Snapshot, SpecText } from '../../types'
import { Caption, GAP, Section, statusColor, Title, Toolbar } from './style'

export const EPICS_EMPTY = 'No epics yet. New epic adds the first, as ws epic new does.'

// D022: the shown status, else the stored one, else `unknown`.
export function shownStatus(row: { status: string | null; storedStatus: string | null }): string {
  return row.status ?? row.storedStatus ?? 'unknown'
}

export function findRef(snapshot: Snapshot, ref: string): { epic: Epic; feature: Feature | null } | null {
  for (const epic of snapshot.epics ?? []) {
    if (epic.id === ref) return { epic, feature: null }
    const feature = epic.features.find(f => f.ref === ref)
    if (feature) return { epic, feature }
  }
  return null
}

function linked(workstreams: string[]): string {
  return workstreams.length > 0 ? ` · ${workstreams.join(', ')}` : ''
}

function RefRow(ui: any, ref: string, label: string, row: Epic | Feature, indent: boolean, onOpen: (ref: string) => void) {
  const { Text, Button } = ui
  const status = shownStatus(row)
  return (
    <Button key={`epic:${ref}`} plain onPress={() => onOpen(ref)}>
      <Text>{indent ? '  ' : ''}</Text>
      <Text weight="semibold">{label}</Text> <Text color={statusColor(status)}>{status}</Text>
      <Text dimColor>{linked(row.workstreams)}</Text>
    </Button>
  )
}

export type EpicsProps = {
  snapshot: Snapshot
  onBack: () => void
  onOpen: (ref: string) => void
  onNewEpic: () => void
}

export function Epics(ui: any, props: EpicsProps) {
  const { Box, Text, Button } = ui
  const epics = props.snapshot.epics ?? []
  return (
    <Box flexDirection="column" gap={GAP.screen}>
      <Box flexDirection="column" gap={GAP.row}>
        {Title(ui, 'Epics')}
        {Caption(ui, 'Each epic, its features, their status and the workstreams linked to them.')}
      </Box>
      {Section(
        ui,
        null,
        'promptBorder',
        epics.length === 0 && <Text dimColor>{EPICS_EMPTY}</Text>,
        epics.map(epic => [
          RefRow(ui, epic.id, epic.title ? `${epic.id}: ${epic.title}` : epic.id, epic, false, props.onOpen),
          ...epic.features.map(f => RefRow(ui, f.ref, f.title ? `${f.id}: ${f.title}` : f.id, f, true, props.onOpen)),
        ]),
      )}
      {Toolbar(
        ui,
        <Button key="back" onPress={props.onBack}>
          Back
        </Button>,
        <Button key="epic-new" onPress={props.onNewEpic}>
          New epic
        </Button>,
      )}
    </Box>
  )
}

export type EpicPageProps = {
  snapshot: Snapshot
  ref: string
  spec: SpecText | null
  onBack: () => void
  onNewFeature: (epic: string) => void
  onPick: (kind: EpicPick['kind'], ref: string) => void
}

export function EpicPage(ui: any, props: EpicPageProps) {
  const { Box, Text, Button } = ui
  const found = findRef(props.snapshot, props.ref)
  if (!found) {
    return (
      <Box flexDirection="column" gap={GAP.screen}>
        <Text dimColor>No epic or feature called {props.ref} in the epics index.</Text>
        {Toolbar(ui, <Button key="back" onPress={props.onBack}>Back</Button>)}
      </Box>
    )
  }
  const row: Epic | Feature = found.feature ?? found.epic
  const status = shownStatus(row)
  const spec = props.spec?.ref === props.ref ? props.spec : null
  return (
    <Box flexDirection="column" gap={GAP.screen}>
      <Box flexDirection="column" gap={GAP.row}>
        {Title(ui, row.title ? `${props.ref}: ${row.title}` : props.ref, <Text color={statusColor(status)}>{status}</Text>)}
        {row.summary && Caption(ui, row.summary)}
      </Box>
      {Section(
        ui,
        'Workstreams',
        'subtle',
        <Text key="linked">{row.workstreams.length > 0 ? `Linked: ${row.workstreams.join(', ')}` : 'No workstream is linked.'}</Text>,
        found.feature?.implementedBy.map(by => (
          <Text key={`by:${by.workstream}`}>
            Implemented by {by.workstream} ({by.commit ?? 'no commit'})
          </Text>
        )),
      )}
      {Section(
        ui,
        row.spec,
        'subtle',
        spec?.error ? <Text color="error">{spec.error}</Text> : <Text key="spec">{spec?.text ?? 'Reading the spec…'}</Text>,
      )}
      {Toolbar(
        ui,
        <Button key="back" onPress={props.onBack}>
          Back
        </Button>,
        !found.feature && (
          <Button key="epic-new-feature" onPress={() => props.onNewFeature(found.epic.id)}>
            New feature
          </Button>
        ),
        row.statusChoices.length > 0 && (
          <Button key="epic-status" onPress={() => props.onPick('status', props.ref)}>
            Set status
          </Button>
        ),
        row.linkable.length > 0 && (
          <Button key="epic-link" onPress={() => props.onPick('link', props.ref)}>
            Link
          </Button>
        ),
        row.unlinkable.length > 0 && (
          <Button key="epic-unlink" onPress={() => props.onPick('unlink', props.ref)}>
            Unlink
          </Button>
        ),
      )}
    </Box>
  )
}

// The row's own list for a choice screen: nothing here decides what is allowed.
export function pickChoices(snapshot: Snapshot, pick: EpicPick): string[] {
  const found = findRef(snapshot, pick.ref)
  if (!found) return []
  const row: Epic | Feature = found.feature ?? found.epic
  if (pick.kind === 'status') return row.statusChoices
  return pick.kind === 'link' ? row.linkable : row.unlinkable
}

const PICK_TITLES = { status: 'Set the stored status of', link: 'Link a workstream to', unlink: 'Unlink a workstream from' } as const

export type PickProps = {
  snapshot: Snapshot
  pick: EpicPick
  onChoose: (value: string) => void
  onCancel: () => void
}

export function PickScreen(ui: any, props: PickProps) {
  const { Box, Text, Button } = ui
  const choices = pickChoices(props.snapshot, props.pick)
  return (
    <Box flexDirection="column" gap={GAP.screen}>
      {Title(ui, `${PICK_TITLES[props.pick.kind]} ${props.pick.ref}`)}
      {Section(
        ui,
        null,
        'promptBorder',
        choices.length === 0 && <Text dimColor>Nothing to choose any more.</Text>,
        choices.map(value => (
          <Button key={`pick:${value}`} plain onPress={() => props.onChoose(value)}>
            {value}
          </Button>
        )),
      )}
      {Toolbar(ui, <Button key="cancel" onPress={props.onCancel}>Cancel</Button>)}
    </Box>
  )
}

// The commit the write makes, as ws act words it: `epic <ref>: <action>[ <status|ws>]`.
export function epicCommitLine(confirm: EpicConfirm): string {
  const detail = confirm.action === 'epic-status' ? confirm.status : confirm.workstream
  return `epic ${confirm.ref}: ${confirm.action}${detail ? ` ${detail}` : ''}`
}

export type EpicConfirmProps = {
  confirm: EpicConfirm
  branch: string
  moved: boolean
  onConfirm: () => void
  onCancel: () => void
}

export function EpicConfirmBox(ui: any, props: EpicConfirmProps) {
  const { Text, Button } = ui
  return Section(
    ui,
    'Confirm this write',
    'warning',
    <Text>
      This commits <Text bold>{epicCommitLine(props.confirm)}</Text> on {props.branch}.
    </Text>,
    props.moved && (
      <Text color="warning">The registry or the epics index changed since this opened; ws act will refuse it.</Text>
    ),
    Toolbar(
      ui,
      <Button key="confirm" variant="primary" onPress={props.onConfirm}>
        Confirm
      </Button>,
      <Button key="cancel" onPress={props.onCancel}>
        Cancel
      </Button>,
    ),
  )
}
