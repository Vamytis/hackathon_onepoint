import { spawn } from 'node:child_process'
import { createHash, randomUUID } from 'node:crypto'
import { createWriteStream } from 'node:fs'
import { mkdir, readdir, readFile, rm, writeFile } from 'node:fs/promises'
import { dirname, join, relative, resolve, sep } from 'node:path'

export const AXE_KEYS = ['accessibilite', 'securite', 'green']
export const isRunId = (id: string) => /^[0-9a-f-]{36}$/.test(id)

type UploadedFile = { path: string; data: Uint8Array }

const dataDir = () => useRuntimeConfig().dataDir || resolve(process.cwd(), '.data/runs')
const agentDir = () => useRuntimeConfig().agentDir || resolve(process.cwd(), 'agent')
export const repoName = (repo: string) => repo.replace(/[\\/]+$/, '').replace(/\.git$/i, '')
  .split(/[\\/]/).filter(Boolean).pop() || 'projet'
const projectKey = (projectName: string) => {
  const identity = projectName.trim().normalize('NFKD').replace(/[\u0300-\u036f]/g, '')
    .toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'projet'
  return `${identity}-${createHash('sha1').update(identity).digest('hex').slice(0, 8)}`
}

async function readJson<T>(path: string): Promise<T | null> {
  try { return JSON.parse(await readFile(path, 'utf-8')) as T } catch { return null }
}

function uploadedPath(root: string, input: string) {
  const normalized = input.replaceAll('\\', '/')
  const parts = normalized.split('/')
  if (!normalized || normalized.startsWith('/') || parts.some(p => !p || p === '.' || p === '..')) {
    throw new Error(`Chemin de fichier invalide : ${input}`)
  }
  const relativeParts = parts.length > 1 ? parts.slice(1) : parts
  const destination = resolve(root, ...relativeParts)
  const rel = relative(resolve(root), destination)
  if (!rel || rel === '..' || rel.startsWith(`..${sep}`)) {
    throw new Error(`Chemin de fichier invalide : ${input}`)
  }
  return destination
}

async function saveUploadedFiles(root: string, files: UploadedFile[]) {
  await mkdir(root, { recursive: true })
  for (const file of files) {
    const destination = uploadedPath(root, file.path)
    await mkdir(dirname(destination), { recursive: true })
    await writeFile(destination, file.data, { flag: 'wx' })
  }
}

async function findRunDir(id: string) {
  const root = dataDir()
  const legacy = join(root, id)
  if (await readJson(join(legacy, 'meta.json'))) return legacy

  const projects = join(root, 'projects')
  for (const project of await readdir(projects).catch(() => [])) {
    const candidate = join(projects, project, id)
    if (await readJson(join(candidate, 'meta.json'))) return candidate
  }
  return null
}

export async function createRun(input: RunInput): Promise<RunMeta> {
  const projectName = input.projectName?.trim() || repoName(input.repo)
  const key = projectKey(projectName)
  const meta: RunMeta = {
    id: randomUUID(), repo: input.repo, axes: input.axes, model: input.model, noLlm: input.noLlm,
    projectName, projectKey: key, status: 'running', startedAt: new Date().toISOString()
  }
  const dir = join(dataDir(), 'projects', key, meta.id)
  const outDir = join(dir, 'out')
  const sourceDir = join(dir, 'source')
  await mkdir(outDir, { recursive: true })
  await writeFile(join(dir, 'meta.json'), JSON.stringify(meta, null, 2))

  let target: string
  try {
    if (input.uploadedFiles?.length) {
      const sourceName = projectName
      const safeSourceName = sourceName.normalize('NFKD').replace(/[\u0300-\u036f]/g, '')
        .replace(/[^a-zA-Z0-9_-]+/g, '-').replace(/^-+|-+$/g, '') || 'projet'
      target = join(sourceDir, safeSourceName)
      await saveUploadedFiles(target, input.uploadedFiles)
    } else {
      target = /^(https:\/\/|git@)/i.test(input.repo) ? input.repo : resolve(process.cwd(), input.repo)
    }
  } catch (error) {
    await rm(dir, { recursive: true, force: true })
    throw error
  }

  const args = ['audit_agent.py', target, '--out', outDir, '--axes', input.axes.join(',')]
  args.push(...(input.noLlm ? ['--no-llm'] : ['--model', input.model]))
  if (!input.uploadedFiles?.length && /^(https:\/\/|git@)/i.test(input.repo)) {
    args.push('--work-dir', sourceDir)
  }
  if (input.ecoindexUrl) args.push('--ecoindex-url', input.ecoindexUrl)
  if (input.maxCalls) args.push('--max-calls', String(input.maxCalls))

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
    await rm(sourceDir, { recursive: true, force: true }).catch((error: NodeJS.ErrnoException) => {
      log.write(`\nImpossible de supprimer les sources temporaires : ${error.message}\n`)
    })
    log.end()
    await writeFile(join(dir, 'meta.json'), JSON.stringify({
      ...meta, status: ok ? 'done' : 'error', endedAt: new Date().toISOString()
    }, null, 2))
  }
  child.on('error', error => { void finish(false, `\nImpossible de lancer Python : ${error.message}\n`) })
  child.on('close', code => { void finish(code === 0) })
  return meta
}

export async function getRun(id: string): Promise<RunDetail | null> {
  const dir = await findRunDir(id)
  if (!dir) return null
  const storedMeta = await readJson<RunMeta>(join(dir, 'meta.json'))
  if (!storedMeta) return null
  const projectName = storedMeta.projectName?.trim() || repoName(storedMeta.repo)
  const meta = { ...storedMeta, projectName, projectKey: projectKey(projectName) }
  const log = (await readFile(join(dir, 'log.txt'), 'utf-8').catch(() => '')).slice(-4000)
  let report: Report | null = null
  for (const folder of await readdir(join(dir, 'out')).catch(() => [] as string[])) {
    const stored = await readJson<Report>(join(dir, 'out', folder, 'rapport.json'))
    if (stored) {
      report = { ecoindex: null, ecoindexError: null, ...stored }
      break
    }
  }
  return { meta, log, report }
}

export async function listRuns(): Promise<RunSummary[]> {
  const root = dataDir()
  const ids = new Set<string>()
  for (const entry of await readdir(root, { withFileTypes: true }).catch(() => [])) {
    if (entry.isDirectory() && isRunId(entry.name)) ids.add(entry.name)
  }
  const projects = join(root, 'projects')
  for (const project of await readdir(projects, { withFileTypes: true }).catch(() => [])) {
    if (!project.isDirectory()) continue
    for (const entry of await readdir(join(projects, project.name), { withFileTypes: true }).catch(() => [])) {
      if (entry.isDirectory() && isRunId(entry.name)) ids.add(entry.name)
    }
  }

  const rows = await Promise.all([...ids].map(async id => {
    const run = await getRun(id)
    return run ? { ...run.meta, total: run.report?.findings.length ?? null } : null
  }))
  return rows.filter((row): row is RunSummary => !!row).sort((a, b) => b.startedAt.localeCompare(a.startedAt))
}

export async function readMarkdown(id: string) {
  const dir = await findRunDir(id)
  if (!dir) return null
  const out = join(dir, 'out')
  for (const folder of await readdir(out).catch(() => [] as string[])) {
    const text = await readFile(join(out, folder, 'rapport.md'), 'utf-8').catch(() => null)
    if (text) return { name: folder.replace(/[^\w.-]/g, '_'), text }
  }
  return null
}
