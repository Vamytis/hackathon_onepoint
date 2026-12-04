export type Severity = 'critique' | 'majeure' | 'mineure'
export type RunStatus = 'running' | 'done' | 'error'

export interface Finding {
  axe: string; severite: Severity; titre: string; fichier: string
  ligne: number | null; correction: string; source: string; extrait: string
}
export interface FixSuggestion {
  analysis: string; proposedFix: string; patch: string; validation: string
}
export interface EcoindexResult {
  url: string; score: number | null; grade: string | null; ges: number | null; water: number | null
  nodes: number; requests: number; size: number; date: string | null
}
export interface Report {
  repo: string
  meta: { files: number; model: string; calls: number }
  findings: Finding[]
  ecoindex: EcoindexResult | null
  ecoindexError: string | null
}

export interface RunInput {
  repo: string; axes: string[]; model: string; noLlm: boolean; maxCalls?: number
  ecoindexUrl?: string; projectName?: string
  uploadedFiles?: Array<{ path: string; data: Uint8Array }>
}
export interface RunMeta {
  id: string; repo: string; axes: string[]; model: string; noLlm: boolean
  status: RunStatus; startedAt: string; endedAt?: string; projectName?: string; projectKey?: string
}
export interface RunSummary extends RunMeta { total: number | null }
export interface RunDetail { meta: RunMeta; log: string; report: Report | null }
