export default defineEventHandler(async (event) => {
  const id = getRouterParam(event, 'id') ?? ''
  const run = isRunId(id) ? await getRun(id) : null
  if (!run?.report) throw createError({ statusCode: 404, statusMessage: 'Données du rapport introuvables.' })

  const format = getQuery(event).format === 'csv' ? 'csv' : 'json'
  const project = (run.meta.projectName || repoName(run.meta.repo)).replace(/[^\w.-]/g, '_')
  if (format === 'json') {
    setHeader(event, 'Content-Type', 'application/json; charset=utf-8')
    setHeader(event, 'Content-Disposition', `attachment; filename="audit-${project}.json"`)
    return { meta: run.meta, report: run.report }
  }

  const cell = (value: unknown) => {
    const text = String(value ?? '')
    const safe = /^[=+\-@\t\r]/.test(text) ? `'${text}` : text
    return `"${safe.replaceAll('"', '""')}"`
  }
  const rows = [
    ['axe', 'severite', 'titre', 'fichier', 'ligne', 'correction', 'source', 'extrait'],
    ...run.report.findings.map(finding => [
      finding.axe, finding.severite, finding.titre, finding.fichier, finding.ligne,
      finding.correction, finding.source, finding.extrait
    ])
  ]
  setHeader(event, 'Content-Type', 'text/csv; charset=utf-8')
  setHeader(event, 'Content-Disposition', `attachment; filename="audit-${project}.csv"`)
  return '\ufeff' + rows.map(row => row.map(cell).join(',')).join('\r\n')
})
