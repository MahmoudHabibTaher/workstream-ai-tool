// Every call the page makes. It reads what `ws snapshot` and `ws review` report and writes only
// through /api/act, which runs `ws act`.

async function getJson(url) {
  const response = await fetch(url, { headers: { Accept: 'application/json' } })
  const data = await response.json().catch(() => ({ error: `${response.status} from ${url}` }))
  if (!response.ok) throw new Error(data.error ?? `${response.status} from ${url}`)
  return data
}

const q = encodeURIComponent

export const urls = {
  snapshot: ws => (ws ? `/api/snapshot?w=${q(ws)}` : '/api/snapshot'),
  queue: () => '/api/queue',
  review: (ws, task, file, max) =>
    `/api/review?w=${q(ws)}&task=${q(task)}${file ? `&file=${q(file)}` : ''}${max ? `&max=${max}` : ''}`,
  doc: (ws, name) => `/api/doc?w=${q(ws)}&name=${q(name)}`,
  budget: () => '/api/budget',
  spec: ref => `/api/spec?ref=${q(ref)}`,
}

export { getJson }

// A read whose 404 is an answer, not a failure: null then.
export async function getJsonOrNull(url) {
  const response = await fetch(url, { headers: { Accept: 'application/json' } })
  if (response.status === 404) return null
  const data = await response.json().catch(() => ({ error: `${response.status} from ${url}` }))
  if (!response.ok) throw new Error(data.error ?? `${response.status} from ${url}`)
  return data
}

async function post(body) {
  const response = await fetch('/api/act', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  const data = await response.json().catch(() => ({}))
  if (response.status === 200 || response.status === 409) return data
  throw new Error(data.error ?? `act answered ${response.status}`)
}

// { line } when it landed, { refused } when `ws act` said no, thrown when it never got that far.
export async function act({ action, ws, task, revisions }) {
  return post({
    action,
    workstream: ws,
    task,
    expectRegistry: revisions.registry,
    expectTasks: revisions.tasks[ws] ?? null,
  })
}

// An epic write, answered as act's are. Fields its action doesn't take stay undefined, so they
// aren't sent.
export async function actEpic({ action, ref, workstream, title, summary, status, revisions }) {
  return post({
    action,
    ref,
    workstream,
    title,
    summary,
    status,
    expectRegistry: revisions.registry,
    expectEpics: revisions.epics ?? '',
  })
}
