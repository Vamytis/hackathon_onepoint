export type Severity = 'critique' | 'majeure' | 'mineure'
export type RunStatus = 'running' | 'done' | 'error'

export interface Finding {
  axe: string; severite: Severity; titre: string; fichier: string
  ligne: number | null; correction: string; source: string; extrait: string
}
export interface Report { repo: string; meta: { files: number; model: string; calls: number }; findings: Finding[] }

export interface RunInput { repo: string; axes: string[]; model: string; noLlm: boolean; maxCalls?: number }
export interface RunMeta {
  id: string; repo: string; axes: string[]; model: string; noLlm: boolean
  status: RunStatus; startedAt: string; endedAt?: string
}
export interface RunSummary extends RunMeta { total: number | null }
export interface RunDetail { meta: RunMeta; log: string; report: Report | null }
