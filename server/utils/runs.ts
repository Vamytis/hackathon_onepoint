import { spawn } from 'node:child_process'
import { createHash, randomUUID } from 'node:crypto'
import { createWriteStream } from 'node:fs'
import { copyFile, mkdir, readdir, readFile, rm, writeFile } from 'node:fs/promises'
import { dirname, join, relative, resolve, sep } from 'node:path'
import type { AuditReport } from '../../shared/types/audit'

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
const safeProjectName = (projectName: string) => projectName.normalize('NFKD')
  .replace(/[\u0300-\u036f]/g, '').replace(/[^a-zA-Z0-9_-]+/g, '-')
  .replace(/^-+|-+$/g, '') || 'projet'

async function readJson<T>(path: string): Promise<T | null> {
  try { return JSON.parse(await readFile(path, 'utf-8')) as T } catch { return null }
}

async function readReport(path: string): Promise<AuditReport | null> {
  const stored = await readJson<AuditReport>(path)
  return stored ? { repo: stored.repo, meta: stored.meta, findings: stored.findings } : null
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
  const reportsDir = join(dir, 'rapports')
  const sourceDir = join(dir, 'source')
  const safeName = safeProjectName(projectName)
  const reportName = `audit-${safeName}-${meta.startedAt.slice(0, 10)}-${meta.id.slice(0, 8)}.md`
  const reportFile = join(reportsDir, reportName)
  const projectReportsDir = join(process.cwd(), 'rapports', `${safeName}-${key.slice(-8)}`)
  const projectReportFile = join(projectReportsDir, reportName)
  await mkdir(reportsDir, { recursive: true })
  await writeFile(join(dir, 'meta.json'), JSON.stringify(meta, null, 2))

  let target: string
  try {
    if (input.uploadedFiles?.length) {
      target = join(sourceDir, safeName)
      await saveUploadedFiles(target, input.uploadedFiles)
    } else {
      target = /^(https:\/\/|git@)/i.test(input.repo) ? input.repo : resolve(process.cwd(), input.repo)
    }
  } catch (error) {
    await rm(dir, { recursive: true, force: true })
    throw error
  }

  const args = ['audit_agent.py', target, '--out', reportFile, '--axes', input.axes.join(',')]
  args.push(...(input.noLlm ? ['--no-llm'] : ['--model', input.model]))
  if (!input.uploadedFiles?.length && /^(https:\/\/|git@)/i.test(input.repo)) {
    args.push('--work-dir', sourceDir)
  }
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
    let finalOk = ok
    let finalNote = note
    if (ok) {
      try {
        await mkdir(projectReportsDir, { recursive: true })
        await copyFile(reportFile, projectReportFile)
        await copyFile(reportFile.replace(/\.md$/i, '.json'), projectReportFile.replace(/\.md$/i, '.json'))
        finalNote += `\nRapports Markdown et JSON enregistrés dans ${projectReportsDir}\n`
      } catch (error) {
        finalOk = false
        finalNote += `\nImpossible de copier les rapports dans ${projectReportsDir} : ${error instanceof Error ? error.message : String(error)}\n`
      }
    }
    if (finalNote) log.write(finalNote)
    await rm(sourceDir, { recursive: true, force: true }).catch((error: NodeJS.ErrnoException) => {
      log.write(`\nImpossible de supprimer les sources temporaires : ${error.message}\n`)
    })
    log.end()
    await writeFile(join(dir, 'meta.json'), JSON.stringify({
      ...meta, status: finalOk ? 'done' : 'error', endedAt: new Date().toISOString()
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
  let report: AuditReport | null = null
  for (const file of await readdir(join(dir, 'rapports')).catch(() => [] as string[])) {
    if (!file.endsWith('.json')) continue
    report = await readReport(join(dir, 'rapports', file))
    if (report) break
  }
  if (!report) {
    for (const folder of await readdir(join(dir, 'out')).catch(() => [] as string[])) {
      report = await readReport(join(dir, 'out', folder, 'rapport.json'))
      if (report) break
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
  for (const file of await readdir(join(dir, 'rapports')).catch(() => [] as string[])) {
    if (!file.endsWith('.md')) continue
    const text = await readFile(join(dir, 'rapports', file), 'utf-8').catch(() => null)
    if (text) return { name: file.replace(/[^\w.-]/g, '_'), text }
  }
  const out = join(dir, 'out')
  for (const folder of await readdir(out).catch(() => [] as string[])) {
    const text = await readFile(join(out, folder, 'rapport.md'), 'utf-8').catch(() => null)
    if (text) return { name: folder.replace(/[^\w.-]/g, '_'), text }
  }
  return null
}
