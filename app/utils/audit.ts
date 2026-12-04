export const AXES_UI = [
  { key: 'accessibilite', label: 'Accessibilité' },
  { key: 'securite', label: 'Sécurité' },
  { key: 'green', label: 'Green IT' }
]
export const SEVERITIES: Severity[] = ['critique', 'majeure', 'mineure']
export const SEV_BADGE: Record<string, string> = {
  critique: 'severity-critical', majeure: 'severity-major', mineure: 'severity-minor'
}
export const SEV_BAR: Record<string, string> = { critique: 'bg-red-700', majeure: 'bg-amber-600', mineure: 'bg-slate-400' }
export const STATUS_UI: Record<string, { label: string; cls: string }> = {
  running: { label: 'En cours', cls: 'status-running' },
  done: { label: 'Terminé', cls: 'status-done' },
  error: { label: 'Échec', cls: 'status-error' }
}
export const axeLabel = (k: string) => AXES_UI.find(a => a.key === k)?.label ?? k
export const repoName = (r: string) => r.replace(/[\\/]+$/, '').replace(/\.git$/i, '')
  .split(/[\\/]/).filter(Boolean).pop() || r
export const auditOrdinal = (
  run: Pick<RunMeta, 'id' | 'repo' | 'projectName' | 'projectKey'>,
  history: RunSummary[]
) => {
  const projectName = (run.projectName || repoName(run.repo)).toLowerCase()
  const related = history.filter(item => run.projectKey && item.projectKey
    ? item.projectKey === run.projectKey
    : (item.projectName || repoName(item.repo)).toLowerCase() === projectName
  ).sort((a, b) => a.startedAt.localeCompare(b.startedAt))
  const index = related.findIndex(item => item.id === run.id)
  return index < 0 ? related.length + 1 : index + 1
}
export const auditName = (ordinal: number, startedAt: string) => {
  const number = ordinal > 0 ? ` n°${String(ordinal).padStart(2, '0')}` : ''
  const date = new Intl.DateTimeFormat('fr-FR', { dateStyle: 'medium', timeZone: 'Europe/Paris' })
    .format(new Date(startedAt))
  return `Audit${number} · ${date}`
}
export const auditFileName = (ordinal: number, startedAt: string) =>
  `audit-${String(Math.max(1, ordinal)).padStart(2, '0')}-${startedAt.slice(0, 10)}`
export const fileSafeName = (value: string) => value.normalize('NFKD')
  .replace(/[\u0300-\u036f]/g, '').replace(/[^\w.-]+/g, '-').replace(/^-+|-+$/g, '') || 'projet'
