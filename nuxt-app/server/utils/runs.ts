import { spawn } from 'node:child_process'
import { randomUUID } from 'node:crypto'
import { createWriteStream } from 'node:fs'
import { mkdir, readdir, readFile, writeFile } from 'node:fs/promises'
import { join, resolve } from 'node:path'

export const AXE_KEYS = ['accessibilite', 'securite', 'green']
export const isRunId = (id: string) => /^[0-9a-f-]{36}$/.test(id)

const dataDir = () => useRuntimeConfig().dataDir || resolve(process.cwd(), '.data/runs')
const agentDir = () => useRuntimeConfig().agentDir || resolve(process.cwd(), 'agent')
const saveMeta = (m: RunMeta) => writeFile(join(dataDir(), m.id, 'meta.json'), JSON.stringify(m, null, 2))

async function readJson<T>(p: string): Promise<T | null> {
  try { return JSON.parse(await readFile(p, 'utf-8')) as T } catch { return null }
}

export async function createRun(i: RunInput): Promise<RunMeta> {
  const meta: RunMeta = { id: randomUUID(), repo: i.repo, axes: i.axes, model: i.model, noLlm: i.noLlm,
    reviewRounds: i.reviewRounds, status: 'running', startedAt: new Date().toISOString() }
  const dir = join(dataDir(), meta.id)
  await mkdir(join(dir, 'out'), { recursive: true })
  await saveMeta(meta)

  // URL telle quelle ; chemin local résolu depuis la racine du projet (jamais d'option injectable)
  const target = /^(https?:\/\/|git@)/.test(i.repo) ? i.repo : resolve(process.cwd(), i.repo)
  const args = ['audit_agent.py', target, '--out', join(dir, 'out'), '--axes', i.axes.join(',')]
  args.push(...(i.noLlm ? ['--no-llm'] : ['--model', i.model]))
  if (i.maxCalls) args.push('--max-calls', String(i.maxCalls))
  args.push('--review-rounds', String(i.reviewRounds))

  const log = createWriteStream(join(dir, 'log.txt'))
  const child = spawn(useRuntimeConfig().python, args, {
    cwd: agentDir(), env: { ...process.env, PYTHONUNBUFFERED: '1', PYTHONIOENCODING: 'utf-8' }
  })
  child.stdout.pipe(log, { end: false })
  child.stderr.pipe(log, { end: false })

  let ended = false
  const finish = async (ok: boolean, note = '') => {
    if (ended) return
    ended = true
    if (note) log.write(note)
    log.end()
    await saveMeta({ ...meta, status: ok ? 'done' : 'error', endedAt: new Date().toISOString() })
  }
  child.on('error', e => finish(false, `\nImpossible de lancer Python : ${e.message}\n`))
  child.on('close', code => finish(code === 0))
  return meta
}

export async function getRun(id: string): Promise<RunDetail | null> {
  const dir = join(dataDir(), id)
  const meta = await readJson<RunMeta>(join(dir, 'meta.json'))
  if (!meta) return null
  const log = (await readFile(join(dir, 'log.txt'), 'utf-8').catch(() => '')).slice(-4000)
  let report: Report | null = null
  for (const d of await readdir(join(dir, 'out')).catch(() => [] as string[])) {
    report ??= await readJson<Report>(join(dir, 'out', d, 'rapport.json'))
  }
  return { meta, log, report }
}

export async function listRuns(): Promise<RunSummary[]> {
  const ids = (await readdir(dataDir()).catch(() => [] as string[])).filter(isRunId)
  const rows = await Promise.all(ids.map(async (id) => {
    const r = await getRun(id)
    return r ? { ...r.meta, total: r.report?.findings.length ?? null } : null
  }))
  return rows.filter((r): r is RunSummary => !!r).sort((a, b) => b.startedAt.localeCompare(a.startedAt))
}

export async function readMarkdown(id: string) {
  const out = join(dataDir(), id, 'out')
  for (const name of await readdir(out).catch(() => [] as string[])) {
    const text = await readFile(join(out, name, 'rapport.md'), 'utf-8').catch(() => null)
    if (text) return { name: name.replace(/[^\w.-]/g, '_'), text }
  }
  return null
}
