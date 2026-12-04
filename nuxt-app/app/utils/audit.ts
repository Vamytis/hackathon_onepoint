export const AXES_UI = [
  { key: 'accessibilite', label: 'Accessibilité' },
  { key: 'securite', label: 'Sécurité' },
  { key: 'green', label: 'Green IT' }
]
export const SEVERITIES: Severity[] = ['critique', 'majeure', 'mineure']
export const SEV_BADGE: Record<string, string> = {
  critique: 'bg-red-100 text-red-900', majeure: 'bg-amber-100 text-amber-900', mineure: 'bg-slate-200 text-slate-800'
}
export const SEV_BAR: Record<string, string> = { critique: 'bg-red-700', majeure: 'bg-amber-600', mineure: 'bg-slate-400' }
export const STATUS_UI: Record<string, { label: string; cls: string }> = {
  running: { label: 'En cours', cls: 'bg-sky-100 text-sky-900' },
  done: { label: 'Terminé', cls: 'bg-emerald-100 text-emerald-900' },
  error: { label: 'Échec', cls: 'bg-red-100 text-red-900' }
}
export const axeLabel = (k: string) => AXES_UI.find(a => a.key === k)?.label ?? k
export const repoName = (r: string) => r.replace(/[\\/]+$/, '').replace(/\.git$/i, '')
  .split(/[\\/]/).filter(Boolean).pop() || r
export const fmtDate = (s: string) =>
  new Date(s).toLocaleString('fr-FR', { dateStyle: 'short', timeStyle: 'short', timeZone: 'Europe/Paris' })
