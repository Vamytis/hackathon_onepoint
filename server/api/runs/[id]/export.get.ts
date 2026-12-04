export default defineEventHandler(async (event) => {
  const id = getRouterParam(event, 'id') ?? ''
  const run = isRunId(id) ? await getRun(id) : null
  if (!run?.report) throw createError({ statusCode: 404, statusMessage: 'Données du rapport introuvables.' })

  const format = getQuery(event).format === 'csv' ? 'csv' : 'json'
  const projectRuns = (await listRuns())
    .filter(item => item.projectKey === run.meta.projectKey)
    .sort((a, b) => a.startedAt.localeCompare(b.startedAt))
  const ordinal = Math.max(1, projectRuns.findIndex(item => item.id === id) + 1)
  const project = (run.meta.projectName || repoName(run.meta.repo)).normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '').replace(/[^a-zA-Z0-9._-]+/g, '-').replace(/^-+|-+$/g, '') || 'projet'
  const name = `${project}-audit-${String(ordinal || 1).padStart(2, '0')}-${run.meta.startedAt.slice(0, 10)}`
  if (format === 'json') {
    setHeader(event, 'Content-Type', 'application/json; charset=utf-8')
    setHeader(event, 'Content-Disposition', `attachment; filename="${name}.json"`)
    return { meta: run.meta, report: run.report }
  }

  const cell = (value: unknown) => {
    const text = String(value ?? '')
    const safe = /^[=+\-@\t\r]/.test(text) ? `'${text}` : text
    return `"${safe.replaceAll('"', '""')}"`
  }
  const rows = [
    ['axe', 'severite', 'titre', 'fichier', 'ligne', 'correction', 'source', 'extrait', 'contexte'],
    ...run.report.findings.map(finding => [
      finding.axe, finding.severite, finding.titre, finding.fichier, finding.ligne,
      finding.correction, finding.source, finding.extrait, finding.contexte ?? ''
    ])
  ]
  setHeader(event, 'Content-Type', 'text/csv; charset=utf-8')
  setHeader(event, 'Content-Disposition', `attachment; filename="${name}.csv"`)
  return '\ufeff' + rows.map(row => row.map(cell).join(',')).join('\r\n')
})
