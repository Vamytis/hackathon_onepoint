import { spawn } from 'node:child_process'
import { join, resolve } from 'node:path'

const MAX_OUTPUT = 64 * 1024
const TIMEOUT_MS = 305_000

export default defineEventHandler(async (event) => {
  const id = getRouterParam(event, 'id') ?? ''
  const index = Number(getRouterParam(event, 'index'))
  const run = isRunId(id) ? await getRun(id) : null
  if (!run?.report) {
    throw createError({ statusCode: 404, statusMessage: 'Rapport introuvable.' })
  }
  if (!Number.isSafeInteger(index) || index < 0 || index >= run.report.findings.length) {
    throw createError({ statusCode: 404, statusMessage: 'Constat introuvable.' })
  }
  const config = useRuntimeConfig()
  const agentDir = config.agentDir || resolve(process.cwd(), 'agent')
  const script = join(agentDir, 'suggest_fix.py')
  const finding = run.report.findings[index]

  return await new Promise((resolveResult, rejectResult) => {
    const child = spawn(config.python, [script], {
      cwd: agentDir,
      env: { ...process.env, PYTHONUNBUFFERED: '1', PYTHONIOENCODING: 'utf-8' }
    })
    let stdout = ''
    let stderr = ''
    let settled = false
    const timer = setTimeout(() => {
      child.kill('SIGTERM')
      fail(createError({ statusCode: 504, statusMessage: 'La génération IA a dépassé le délai autorisé.' }))
    }, TIMEOUT_MS)

    function fail(error: Error) {
      if (settled) return
      settled = true
      clearTimeout(timer)
      rejectResult(error)
    }

    child.stdout.setEncoding('utf8')
    child.stderr.setEncoding('utf8')
    child.stdout.on('data', (chunk: string) => {
      stdout += chunk
      if (stdout.length > MAX_OUTPUT) {
        child.kill('SIGTERM')
        fail(createError({ statusCode: 502, statusMessage: 'La réponse IA dépasse la taille autorisée.' }))
      }
    })
    child.stderr.on('data', (chunk: string) => {
      stderr = (stderr + chunk).slice(-MAX_OUTPUT)
    })
    child.stdin.on('error', (error) => {
      fail(createError({ statusCode: 503, statusMessage: `Impossible d’envoyer le constat à l’assistant IA : ${error.message}` }))
    })
    child.on('error', (error) => {
      fail(createError({ statusCode: 503, statusMessage: `Impossible de lancer l’assistant IA : ${error.message}` }))
    })
    child.on('close', (code) => {
      if (settled) return
      clearTimeout(timer)
      if (code !== 0) {
        fail(createError({
          statusCode: 502,
          statusMessage: stderr.trim().slice(-800) || 'L’assistant IA n’a pas pu générer de proposition.'
        }))
        return
      }
      try {
        resolveResult(JSON.parse(stdout))
        settled = true
      } catch {
        fail(createError({ statusCode: 502, statusMessage: 'La réponse de l’assistant IA est invalide.' }))
      }
    })
    child.stdin.end(JSON.stringify({ model: run.meta.model, finding }))
  })
})
