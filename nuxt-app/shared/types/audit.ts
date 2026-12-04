export type Severity = 'critique' | 'majeure' | 'mineure'
export type RunStatus = 'running' | 'done' | 'error'

export interface Finding {
  axe: string; severite: Severity; titre: string; fichier: string
  ligne: number | null; correction: string; source: string; extrait: string; revue?: string
}
export interface ReviewStats {
  bruts: number; final: number; rejetes_garde_fou: number; rejetes_relecture: number; reclasses: number
  corrections_reecrites: number; doublons_supprimes: number; tours_relecture: number; relus: number
  problemes_residuels: string[]
}
export interface Report {
  repo: string; meta: { files: number; model: string; calls: number; review?: ReviewStats | null }; findings: Finding[]
}

export interface RunInput {
  repo: string; axes: string[]; model: string; noLlm: boolean; maxCalls?: number; reviewRounds: number
}
export interface RunMeta {
  id: string; repo: string; axes: string[]; model: string; noLlm: boolean; reviewRounds?: number
  status: RunStatus; startedAt: string; endedAt?: string
}
export interface RunSummary extends RunMeta { total: number | null }
export interface RunDetail { meta: RunMeta; log: string; report: Report | null }
