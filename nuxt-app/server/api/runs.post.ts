import { lookup } from 'node:dns/promises'
import { isIP } from 'node:net'

const MAX_UPLOAD_BYTES = 30 * 1024 * 1024
const MAX_UPLOAD_FILES = 3000

function parseAxes(value: unknown): string[] {
  let axes = value
  if (typeof value === 'string') {
    try { axes = JSON.parse(value) } catch { axes = [] }
  }
  return Array.isArray(axes) ? axes.filter((axis): axis is string =>
    typeof axis === 'string' && AXE_KEYS.includes(axis)) : []
}

function githubRepoUrl(value: string) {
  try {
    const url = new URL(value)
    const parts = url.pathname.split('/').filter(Boolean)
    return url.protocol === 'https:' && url.hostname === 'github.com' &&
      !url.username && !url.password && !url.search && !url.hash &&
      parts.length === 2 && parts.every(part => part !== '.' && part !== '..')
  } catch {
    return false
  }
}

function publicAddress(address: string) {
  if (isIP(address) === 4) {
    const [a, b, c] = address.split('.').map(Number)
    return !(a === 0 || a === 10 || a === 127 || (a === 169 && b === 254) ||
      (a === 172 && b >= 16 && b <= 31) || (a === 192 && (b === 0 || b === 168)) ||
      (a === 198 && (b === 18 || b === 19 || (b === 51 && c === 100))) ||
      (a === 203 && b === 0 && c === 113) || (a === 100 && b >= 64 && b <= 127) || a >= 224)
  }
  const firstGroup = address.split(':')[0].toLowerCase()
  return isIP(address) === 6 && /^[23]/.test(firstGroup) && !address.toLowerCase().startsWith('2001:db8:')
}

async function publicSiteUrl(value: string) {
  try {
    const url = new URL(value)
    const hostname = url.hostname.toLowerCase().replace(/^\[|\]$/g, '').replace(/\.$/, '')
    if (url.protocol !== 'https:' || !hostname || url.username || url.password || url.hash || value.length > 2048 ||
      hostname === 'localhost' || hostname.endsWith('.localhost') || hostname.endsWith('.local')) return false
    const addresses = isIP(hostname) ? [{ address: hostname }] : await lookup(hostname, { all: true, verbatim: true })
    return addresses.length > 0 && addresses.every(({ address }) => publicAddress(address))
  } catch {
    return false
  }
}

export default defineEventHandler(async (event) => {
  let repo = ''
  let projectName = ''
  let axes: string[] = []
  let model = ''
  let noLlm = false
  let ecoindexUrl = ''
  let maxCalls = 0
  let uploadedFiles: Array<{ path: string; data: Uint8Array }> | undefined

  if ((getHeader(event, 'content-type') ?? '').includes('multipart/form-data')) {
    const contentLength = Number(getHeader(event, 'content-length') ?? 0)
    if (contentLength > MAX_UPLOAD_BYTES + 1024 * 1024) {
      throw createError({ statusCode: 413, statusMessage: 'Le dossier dépasse la limite de 30 Mo.' })
    }
    const parts = await readMultipartFormData(event) ?? []
    const fields = new Map<string, string>()
    const paths: string[] = []
    for (const part of parts) {
      if (!part.filename && part.name === 'paths') paths.push(part.data.toString('utf-8'))
      else if (!part.filename && part.name) fields.set(part.name, part.data.toString('utf-8'))
    }
    const files = parts.filter(part => part.name === 'files' && part.filename)
    if (!files.length) {
      throw createError({ statusCode: 400, statusMessage: 'Sélectionnez un dossier contenant des fichiers.' })
    }
    if (paths.length !== files.length) {
      throw createError({ statusCode: 400, statusMessage: 'La structure du dossier envoyé est invalide.' })
    }
    if (files.length > MAX_UPLOAD_FILES) {
      throw createError({ statusCode: 413, statusMessage: `Limite de ${MAX_UPLOAD_FILES} fichiers dépassée.` })
    }
    const totalBytes = files.reduce((total, file) => total + file.data.length, 0)
    if (totalBytes > MAX_UPLOAD_BYTES) {
      throw createError({ statusCode: 413, statusMessage: 'Le dossier dépasse la limite de 30 Mo.' })
    }

    projectName = String(fields.get('projectName') ?? '').trim().slice(0, 80)
    repo = projectName || String(files[0].filename).split(/[\\/]/)[0] || 'projet importé'
    axes = parseAxes(fields.get('axes'))
    model = String(fields.get('model') ?? '')
    noLlm = fields.get('noLlm') === 'true'
    ecoindexUrl = String(fields.get('ecoindexUrl') ?? '').trim()
    maxCalls = Number(fields.get('maxCalls')) || 0
    uploadedFiles = files.map((file, index) => ({ path: paths[index] ?? '', data: file.data }))
  } else {
    const body = await readBody<Partial<RunInput>>(event)
    repo = String(body?.repo ?? '').trim()
    projectName = String(body?.projectName ?? '').trim().slice(0, 80)
    axes = parseAxes(body?.axes)
    model = String(body?.model ?? '')
    noLlm = !!body?.noLlm
    ecoindexUrl = String(body?.ecoindexUrl ?? '').trim()
    maxCalls = Number(body?.maxCalls) || 0
  }

  if (!repo || !axes.length) {
    throw createError({ statusCode: 400, statusMessage: 'Indiquez un dépôt et au moins un axe.' })
  }
  if (!uploadedFiles && !githubRepoUrl(repo)) {
    throw createError({ statusCode: 400, statusMessage: 'Utilisez une URL GitHub HTTPS au format github.com/proprietaire/depot.' })
  }
  if (ecoindexUrl && !await publicSiteUrl(ecoindexUrl)) {
    throw createError({ statusCode: 400, statusMessage: 'L’URL EcoIndex doit être une adresse HTTPS valide, sans identifiants.' })
  }

  const safeModel = /^[a-z][\w.:\/-]{0,79}$/i.test(model) ? model : 'ollama/qwen3.5:4b'
  return createRun({
    repo, projectName, axes, model: safeModel, noLlm,
    maxCalls: Math.max(0, Math.min(500, maxCalls)), ecoindexUrl,
    uploadedFiles
  })
})
