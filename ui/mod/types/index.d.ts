// The pane's state contract and the shape of the read model it draws.
// Snapshot mirrors `ws snapshot` (snapshotVersion 1). The CLI owns it, in
// schema/snapshot.schema.json, and this file only names what the pane reads.

export type Progress = {
  total: number
  todo: number
  'in-progress': number
  blocked: number
  done: number
  deferred: number
}

export type RegistryRow = {
  id: string
  title: string
  summary: string
  status: 'planned' | 'active' | 'paused' | 'done' | 'abandoned'
  dependsOn: string[]
  progress: Progress
  progressStale: boolean
  // What each prompt button leaves in the box, in order. Empty for a closed row.
  launches: Launch[]
}

// A launch's prompt is the CLI's text; `ask` names what the person must add at its end.
export type Launch = { kind: string; prompt: string; ask?: string }

// One `ws launch check` result: `blocking` says whether its failure stops the launch.
export type Check = { id: string; ok: boolean; blocking: boolean; message: string }

// The last pre-flight the person asked for. `launch` is the row's, or null for run-task,
// whose prompt comes from `ws launch argv`. `error` is a check or prompt that could not be
// had; then nothing was filled.
export type Preflight = {
  ws: string
  kind: string
  task: string | null
  launch: Launch | null
  checks: Check[]
  blocked: boolean
  filled: boolean
  error: string | null
}

export type ActAction = 'pause' | 'resume' | 'unclaim' | 'sync'

// What a write button asks for; the pane pins the revisions when it opens the confirm.
export type ActRequest = { action: ActAction; task: string | null }

// The registry hash and this workstream's own tasks hash, held when the confirm opened (R1).
// ws act compares them; an empty tasks hash sends no --expect-tasks.
export type ActRevisions = { registry: string; tasks: string }

export type Confirm = ActRequest & { revisions: ActRevisions }

// An epic write: its own path, not an ActAction (T11). It carries a ref and text, and the
// revisions held when the flow opened, which ws act compares (R5).
export type EpicAction = 'epic-new' | 'epic-status' | 'link' | 'unlink'

export type EpicRevisions = { registry: string; epics: string }

export type EpicConfirm = {
  action: EpicAction
  ref: string
  workstream: string | null
  title: string | null
  summary: string | null
  status: string | null
  revisions: EpicRevisions
}

// A choice screen drawn as Buttons from one row's own list (T9).
export type EpicPickKind = 'status' | 'link' | 'unlink'

export type EpicPick = { kind: EpicPickKind; ref: string; revisions: EpicRevisions }

export type ImplementedBy = { workstream: string; commit: string | null }

// One epic or feature as the snapshot gives it. `status` is the shown status, which may be
// null; the pane then shows `storedStatus`, then `unknown` (D022), and works out nothing.
export type EpicFacts = {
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

export type Feature = EpicFacts & { ref: string; implementedBy: ImplementedBy[] }

export type Epic = EpicFacts & { features: Feature[] }

// An epic's or feature's spec text, read for its page.
export type SpecText = { ref: string; text: string | null; error: string | null }

export type FindingAction = {
  action: ActAction
  workstream: string | null
  task: string | null
}

export type Finding = {
  kind: string
  level: 'error' | 'warning'
  workstream: string | null
  task: string | null
  message: string
  actions: FindingAction[]
}

export type Snapshot = {
  snapshotVersion: 1
  repoRoot: string
  integrationBranch: string
  registry: RegistryRow[]
  revisions: { registry: string; tasks: Record<string, string>; epics?: string }
  // The epics index, each epic with its features; absent from a CLI older than epics.
  epics?: Epic[]
  // The id rule, in words and as a pattern; absent from a CLI before it, when ids are asked
  // with no early check. ws act still judges every write (R3).
  idRule?: IdRule
  watch: string[]
  health: Finding[]
  git: { branch?: string; error?: string }
  // Present only for `snapshot -w <id>`.
  tasks?: Task[]
  wave?: Wave
  paths?: Paths
  scope?: Scope
  baseline?: Baseline
}

export type IdRule = { pattern: string; text: string }

export type Scope = { inScope: string[]; outOfScope: string[]; rule: string }

export type BaselineKey = {
  key: string
  command: string
  exit: number | null
  findings: number | null
  recordedAt: string | null
  commit: string | null
}

export type Baseline = { keys: BaselineKey[]; errors: string[] }

export type Task = {
  id: string
  phase: number
  priority: number
  status: 'todo' | 'in-progress' | 'blocked' | 'done' | 'deferred'
  title: string
  summary: string
  acceptanceText: string[]
  verifyCommands: { label: string; command: string }[]
  files: string[]
  notes: string
  mode: 'background' | 'foreground'
  requires: string[]
  blockedBy: string[]
  // The tasks that list this one in their blockedBy.
  unblocks: string[]
  needsUserDecision: boolean
  startedAt: string | null
  claimedBy?: string | null
}

export type Wave = {
  state: 'ready' | 'finished' | 'stuck'
  phase: number | null
  ids: string[]
  open: string[]
  leftovers: string[]
}

export type ReviewRange = { from: string | null; to: string | null; kind: 'merge' | 'commit' | 'branch' | 'none' }

export type ReviewFile = { path: string; added: number | null; removed: number | null }

export type ReviewData = {
  task: string
  evidence: string | null
  range: ReviewRange
  files: ReviewFile[]
  hunks?: { path: string; text: string; truncated: boolean }
  error?: string
}

export type ReviewScreen = { review: ReviewData; evidence: string | null }

export type FeedTab = 'handoff' | 'progress' | 'decisions' | 'plan'

export type Paths = Partial<Record<FeedTab, string>>

export type Feed = { tab: FeedTab; text: string | null; error: string | null }

// Detail's sub-screens.
export type Sub = 'tasks' | 'graph' | 'overview'

export type View = {
  screen: 'registry' | 'detail' | 'task' | 'feed' | 'health' | 'review' | 'epics' | 'epic'
  sub: Sub
  confirm: Confirm | null
  // The epic or feature whose page is open, a choice screen over it, and a pending epic write.
  ref: string | null
  pick: EpicPick | null
  epicConfirm: EpicConfirm | null
  ws: string | null
  // The task whose page is open, or whose review is.
  task: string | null
  tab: FeedTab
  page: number
  showDone: boolean
}

declare module 'claude-code' {
  interface PluginState {
    'workstreams-pane': {
      view: Shaped<View>
      snapshot: Shaped<Snapshot | null>
      feed: Shaped<Feed | null>
      review: Shaped<ReviewScreen | null>
      preflight: Shaped<Preflight | null>
      spec: Shaped<SpecText | null>
      root: string | null
      error: string | null
      actError: string | null
      actWarning: string | null
      isOpen: boolean
    }
  }
}
