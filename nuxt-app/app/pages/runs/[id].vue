<script setup lang="ts">
const id = String(useRoute().params.id)
const { data, error, refresh } = await useFetch<RunDetail>(`/api/runs/${id}`)
const { data: history } = await useFetch<RunSummary[]>('/api/runs', { default: () => [] })

let timer: ReturnType<typeof setInterval>
onMounted(() => {
  timer = setInterval(() => {
    if (data.value?.meta.status === 'running') refresh()
  }, 2000)
})
onBeforeUnmount(() => clearInterval(timer))

const filters = reactive({ axis: '', severity: '', source: '', query: '', file: '' })
const comparisonId = ref('')
const fixSuggestions = reactive<Record<number, FixSuggestion>>({})
const fixErrors = reactive<Record<number, string>>({})
const fixBusy = ref<number | null>(null)
const copiedIndex = ref<number | null>(null)
const exportError = ref('')
const findings = computed(() => data.value?.report?.findings ?? [])
const projectRuns = computed(() => (history.value ?? [])
  .filter(run => run.id !== id && run.status === 'done' && run.total !== null && (
    (run.projectKey && run.projectKey === data.value?.meta.projectKey) ||
    (!run.projectKey &&
      (run.projectName || repoName(run.repo)).toLowerCase() ===
      (data.value?.meta.projectName || repoName(data.value?.meta.repo ?? '')).toLowerCase())
  ))
  .sort((a, b) => b.startedAt.localeCompare(a.startedAt)))
const comparison = computed(() => projectRuns.value.find(run => run.id === comparisonId.value) ??
  projectRuns.value.find(run => run.startedAt < (data.value?.meta.startedAt ?? '')) ??
  projectRuns.value[0] ?? null)
const comparisonDetail = ref<RunDetail | null>(null)
const comparisonError = ref('')
watch(comparison, async run => {
  comparisonDetail.value = null
  comparisonError.value = ''
  if (!run) return
  try {
    comparisonDetail.value = await $fetch<RunDetail>(`/api/runs/${run.id}`)
  } catch {
    comparisonError.value = 'Impossible de charger le rapport de comparaison.'
  }
}, { immediate: true })
const comparisonFindings = computed(() => comparisonDetail.value?.report?.findings ?? [])

const matchesFilters = (finding: Finding, includeFile = true) =>
  (!filters.axis || finding.axe === filters.axis) &&
  (!filters.severity || finding.severite === filters.severity) &&
  (!filters.source || (filters.source === 'ia' ? finding.source.startsWith('agent') : !finding.source.startsWith('agent'))) &&
  (!includeFile || !filters.file || finding.fichier === filters.file) &&
  (!filters.query || `${finding.titre} ${finding.fichier} ${finding.extrait} ${finding.contexte ?? ''}`.toLowerCase().includes(filters.query.toLowerCase()))
const shownEntries = computed(() => findings.value
  .map((finding, index) => ({ finding, index }))
  .filter(({ finding }) => matchesFilters(finding)))
const shown = computed(() => shownEntries.value.map(entry => entry.finding))
const count = (axis: string, severity?: Severity) => findings.value.filter(finding =>
  (!axis || finding.axe === axis) && (!severity || finding.severite === severity)).length
const files = computed(() => {
  const grouped = new Map<string, Finding[]>()
  for (const finding of findings.value.filter(finding => matchesFilters(finding, false))) {
    grouped.set(finding.fichier, [...(grouped.get(finding.fichier) ?? []), finding])
  }
  return [...grouped].map(([file, entries]) => ({
    file,
    total: entries.length,
    critical: entries.filter(entry => entry.severite === 'critique').length,
    major: entries.filter(entry => entry.severite === 'majeure').length
  })).sort((a, b) => b.critical - a.critical || b.major - a.major || b.total - a.total).slice(0, 8)
})
const hasFilters = computed(() => Object.values(filters).some(Boolean))

function resetFilters() {
  Object.assign(filters, { axis: '', severity: '', source: '', query: '', file: '' })
}

function auditLabel(run: RunSummary) {
  return `${auditName(auditOrdinal(run, history.value ?? []), run.startedAt)} · ${run.total ?? '—'} constat(s)`
}

function requestError(error: unknown) {
  if (typeof error === 'object' && error !== null && 'data' in error) {
    const data = error.data
    if (typeof data === 'object' && data !== null && 'statusMessage' in data &&
      typeof data.statusMessage === 'string') return data.statusMessage
  }
  return 'La génération de la proposition a échoué.'
}

async function requestFix(index: number) {
  if (fixBusy.value !== null) return
  fixBusy.value = index
  fixErrors[index] = ''
  copiedIndex.value = null
  delete fixSuggestions[index]
  try {
    fixSuggestions[index] = await $fetch<FixSuggestion>(`/api/runs/${id}/findings/${index}/fix`, {
      method: 'POST'
    })
  } catch (error) {
    fixErrors[index] = requestError(error)
  } finally {
    fixBusy.value = null
  }
}

function copyWithFallback(value: string) {
  const input = document.createElement('textarea')
  input.value = value
  input.setAttribute('readonly', '')
  Object.assign(input.style, { position: 'fixed', opacity: '0', inset: '0 auto auto 0' })
  document.body.append(input)
  input.select()
  try {
    return document.execCommand('copy')
  } finally {
    input.remove()
  }
}

async function copyCode(index: number) {
  const code = fixSuggestions[index]?.code.trim()
  if (!code) {
    fixErrors[index] = 'L’IA n’a pas fourni de bloc de code prêt à copier.'
    return
  }
  fixErrors[index] = ''
  try {
    if (!navigator.clipboard?.writeText) throw new Error('Clipboard API indisponible')
    await navigator.clipboard.writeText(code)
  } catch {
    try {
      if (!copyWithFallback(code)) throw new Error('Échec de la copie')
    } catch {
      fixErrors[index] = 'La copie a échoué. Sélectionnez le code et copiez-le manuellement.'
      return
    }
  }
  copiedIndex.value = index
}

function exportCsv() {
  const meta = data.value?.meta
  if (!meta) {
    exportError.value = 'Les données du rapport ne sont plus disponibles.'
    return
  }
  exportError.value = ''
  const cell = (value: unknown) => {
    const text = String(value ?? '')
    const safe = /^[=+\-@\t\r]/.test(text) ? `'${text}` : text
    return `"${safe.replaceAll('"', '""')}"`
  }
  const rows = [
    ['axe', 'severite', 'titre', 'fichier', 'ligne', 'correction', 'source', 'extrait', 'contexte'],
    ...shown.value.map(finding => [
      finding.axe, finding.severite, finding.titre, finding.fichier, finding.ligne,
      finding.correction, finding.source, finding.extrait, finding.contexte ?? ''
    ])
  ]
  const blob = new Blob(['\ufeff', rows.map(row => row.map(cell).join(',')).join('\r\n')], {
    type: 'text/csv;charset=utf-8'
  })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  const ordinal = auditOrdinal(meta, history.value ?? [])
  link.download = `${fileSafeName(meta.projectName || repoName(meta.repo))}-${auditFileName(ordinal, meta.startedAt)}-constats.csv`
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

function diffKey(finding: Finding) {
  return `${finding.axe}|${finding.fichier}|${finding.titre}`
}

function compare(current: Finding[], previous: Finding[]) {
  const group = (list: Finding[]) => list.reduce((map, finding) => {
    const key = diffKey(finding)
    map.set(key, [...(map.get(key) ?? []), finding])
    return map
  }, new Map<string, Finding[]>())
  const currentMap = group(current)
  const previousMap = group(previous)
  let added = 0
  let fixed = 0
  let kept = 0
  for (const [key, entries] of currentMap) {
    const previousCount = previousMap.get(key)?.length ?? 0
    kept += Math.min(entries.length, previousCount)
    added += Math.max(0, entries.length - previousCount)
  }
  for (const [key, entries] of previousMap) {
    fixed += Math.max(0, entries.length - (currentMap.get(key)?.length ?? 0))
  }
  return { added, fixed, kept }
}

const diff = computed(() => compare(findings.value, comparisonFindings.value))
</script>

<template>
  <div v-if="error" role="alert" class="surface-card p-8 text-center">
    <h1 class="section-title">Rapport introuvable</h1>
    <NuxtLink to="/" class="btn mt-4">Retour aux projets</NuxtLink>
  </div>

  <div v-else-if="data" class="space-y-6">
    <header class="flex flex-wrap items-end justify-between gap-4">
      <div class="min-w-0">
        <NuxtLink to="/" class="back-link">← Tous les projets</NuxtLink>
        <div class="mt-3 flex flex-wrap items-center gap-3">
          <h1 class="page-title truncate">{{ data.meta.projectName || repoName(data.meta.repo) }}</h1>
          <span :class="['badge', STATUS_UI[data.meta.status]?.cls]">{{ STATUS_UI[data.meta.status]?.label }}</span>
        </div>
        <p class="mt-1 text-sm text-slate-600">
          {{ auditName(auditOrdinal(data.meta, history ?? []), data.meta.startedAt) }}
          · {{ data.report?.meta.files ?? '—' }} fichiers analysés
        </p>
      </div>
      <div v-if="data.report" class="flex flex-wrap gap-2">
        <a :href="`/api/runs/${id}/export?format=json`" class="btn btn-secondary">Exporter JSON</a>
        <button type="button" class="btn" :disabled="!shown.length" @click="exportCsv">Exporter CSV ({{ shown.length }})</button>
      </div>
      <p v-if="exportError" role="alert" class="w-full text-sm text-red-800">{{ exportError }}</p>
    </header>

    <section v-if="!data.report" class="surface-card p-5" aria-labelledby="log-title">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 id="log-title" class="section-title">Journal de l’audit</h2>
          <p v-if="data.meta.status === 'running'" role="status" class="mt-1 text-sm text-slate-600">Analyse en cours, actualisation automatique…</p>
          <p v-else role="alert" class="mt-1 text-sm text-red-800">L’audit s’est arrêté sans rapport. Le journal ci-dessous indique la cause.</p>
        </div>
        <span :class="['badge', STATUS_UI[data.meta.status]?.cls]">{{ STATUS_UI[data.meta.status]?.label }}</span>
      </div>
      <pre class="mt-4 max-h-96 overflow-auto rounded-xl bg-slate-950 p-4 text-xs text-slate-100">{{ data.log || 'En attente de la première ligne…' }}</pre>
    </section>

    <template v-else>
      <section class="grid gap-3 sm:grid-cols-2 xl:grid-cols-4" aria-label="Résumé">
        <button class="metric-card" :aria-pressed="!filters.axis" @click="filters.axis = ''">
          <span class="metric-label">Tous les axes</span>
          <strong class="metric-value">{{ findings.length }}</strong>
          <span class="metric-note">constats détectés</span>
        </button>
        <button v-for="(axis, index) in data.meta.axes" :key="axis" class="metric-card"
          :class="`metric-tone-${index % 3}`" :aria-pressed="filters.axis === axis"
          @click="filters.axis = filters.axis === axis ? '' : axis">
          <span class="metric-label">{{ axeLabel(axis) }}</span>
          <strong class="metric-value">{{ count(axis) }}</strong>
          <span class="metric-note">{{ count(axis, 'critique') }} critiques · {{ count(axis, 'majeure') }} majeurs</span>
        </button>
      </section>

      <section class="grid gap-4 xl:grid-cols-[minmax(0,1.5fr)_minmax(18rem,0.8fr)]">
        <article class="surface-card min-w-0 p-5" aria-labelledby="findings-title">
          <div class="flex flex-wrap items-start justify-between gap-3">
            <div>
              <p class="eyebrow">Analyse détaillée</p>
              <h2 id="findings-title" class="section-title">Constats <span class="text-sm font-normal text-slate-500">({{ shown.length }} / {{ findings.length }})</span></h2>
            </div>
            <button v-if="hasFilters" type="button" class="text-sm font-medium text-brand underline" @click="resetFilters">
              Réinitialiser les filtres
            </button>
          </div>

          <div class="mt-4 grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
            <label class="sr-only" for="finding-search">Rechercher un constat</label>
            <input id="finding-search" v-model="filters.query" type="search" class="field"
              placeholder="Titre, fichier, extrait…" />
            <label class="sr-only" for="finding-severity">Filtrer par sévérité</label>
            <select id="finding-severity" v-model="filters.severity" class="field select-field">
              <option value="">Toutes les sévérités</option>
              <option v-for="severity in SEVERITIES" :key="severity" :value="severity">{{ severity }}</option>
            </select>
            <label class="sr-only" for="finding-source">Filtrer par source</label>
            <select id="finding-source" v-model="filters.source" class="field select-field">
              <option value="">Toutes les sources</option><option value="statique">Règles statiques</option><option value="ia">Agent IA</option>
            </select>
            <label class="sr-only" for="finding-axis">Filtrer par axe</label>
            <select id="finding-axis" v-model="filters.axis" class="field select-field">
              <option value="">Tous les axes</option>
              <option v-for="axis in data.meta.axes" :key="axis" :value="axis">{{ axeLabel(axis) }}</option>
            </select>
          </div>
          <p v-if="filters.file" class="mt-3 text-xs text-slate-600">
            Fichier : {{ filters.file }}
            <button type="button" class="font-semibold underline" @click="filters.file = ''">Retirer</button>
          </p>

          <ul class="mt-3 divide-y divide-slate-100">
            <li v-for="{ finding, index } in shownEntries" :key="`${finding.axe}-${finding.fichier}-${finding.ligne}-${index}`">
              <details class="finding-item">
                <summary class="finding-summary">
                  <span :class="['badge', SEV_BADGE[finding.severite]]">{{ finding.severite }}</span>
                  <span class="min-w-0 flex-1">
                    <strong class="block">{{ finding.titre }}</strong>
                    <span class="mt-1 block truncate font-mono text-xs text-slate-500">
                      {{ finding.fichier }}<template v-if="finding.ligne">:{{ finding.ligne }}</template>
                    </span>
                  </span>
                  <span class="text-right text-xs text-slate-500">{{ axeLabel(finding.axe) }}<br>{{ finding.source.startsWith('agent') ? 'Agent IA' : 'Statique' }}</span>
                </summary>
                <div class="finding-content">
                  <pre v-if="finding.contexte || finding.extrait" class="overflow-x-auto rounded-lg bg-slate-100 p-3 text-xs leading-relaxed"><code>{{ finding.contexte || finding.extrait }}</code></pre>
                  <p class="mt-3 text-sm"><strong>Correction :</strong> {{ finding.correction }}</p>
                </div>
              </details>
              <div class="finding-ai">
                <button type="button" class="btn btn-secondary"
                  :disabled="fixBusy !== null"
                  @click="requestFix(index)">
                  {{ fixBusy === index ? 'Analyse IA en cours…' : 'Proposer une correction avec l’IA' }}
                </button>
                <p v-if="fixErrors[index]" role="alert" class="mt-2 text-sm text-red-800">
                  {{ fixErrors[index] }}
                </p>
                <section v-if="fixSuggestions[index]" class="mt-3 rounded-xl border border-emerald-200 bg-emerald-50/60 p-4" aria-label="Proposition de correction IA">
                  <div class="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <p class="eyebrow">Proposition IA</p>
                      <h3 class="mt-1 font-semibold text-slate-900">Correction suggérée</h3>
                    </div>
                  </div>
                  <p v-if="fixSuggestions[index].formatWarning" role="status" class="mt-3 rounded-lg bg-amber-100 p-3 text-sm text-amber-950">
                    {{ fixSuggestions[index].formatWarning }} Le texte brut n’a pas été vérifié et n’est pas proposé comme code prêt à copier.
                  </p>
                  <p v-if="fixSuggestions[index].reliabilityWarning" role="status" class="mt-3 rounded-lg bg-amber-100 p-3 text-sm text-amber-950">
                    {{ fixSuggestions[index].reliabilityWarning }}
                  </p>
                  <pre v-if="fixSuggestions[index].rawResponse" class="mt-3 max-h-96 overflow-auto whitespace-pre-wrap rounded-lg bg-white p-4 text-sm text-slate-800">{{ fixSuggestions[index].rawResponse }}</pre>
                  <template v-else>
                    <div class="mt-4 space-y-4">
                      <section>
                        <h4 class="text-xs font-bold uppercase tracking-wide text-slate-500">Analyse</h4>
                        <p class="mt-1 whitespace-pre-wrap text-sm leading-relaxed text-slate-700">{{ fixSuggestions[index].analysis }}</p>
                      </section>
                      <section v-if="fixSuggestions[index].evidence">
                        <h4 class="text-xs font-bold uppercase tracking-wide text-slate-500">Preuve dans l’extrait</h4>
                        <pre class="mt-1 overflow-x-auto rounded-lg bg-white p-3 text-xs leading-relaxed text-slate-700"><code>{{ fixSuggestions[index].evidence }}</code></pre>
                      </section>
                      <section>
                        <h4 class="text-xs font-bold uppercase tracking-wide text-slate-500">Étapes de correction</h4>
                        <p class="mt-1 whitespace-pre-wrap text-sm leading-relaxed text-slate-700">{{ fixSuggestions[index].proposedFix }}</p>
                      </section>
                      <section>
                        <div class="flex flex-wrap items-center justify-between gap-2">
                          <h4 class="text-xs font-bold uppercase tracking-wide text-slate-500">Code à copier</h4>
                          <button type="button" class="text-sm font-semibold text-brand underline"
                            :disabled="!fixSuggestions[index].code"
                            @click="copyCode(index)">
                            {{ copiedIndex === index ? 'Code copié' : 'Copier le code' }}
                          </button>
                        </div>
                        <pre v-if="fixSuggestions[index].code" class="mt-2 max-h-96 overflow-auto rounded-lg bg-slate-950 p-4 text-xs leading-relaxed text-slate-100"><code>{{ fixSuggestions[index].code }}</code></pre>
                        <p v-else class="mt-2 rounded-lg bg-white p-3 text-sm text-slate-600">L’IA n’a pas proposé de remplacement fiable avec le seul extrait disponible.</p>
                      </section>
                      <section>
                        <h4 class="text-xs font-bold uppercase tracking-wide text-slate-500">Vérifications</h4>
                        <p class="mt-1 whitespace-pre-wrap text-sm leading-relaxed text-slate-700">{{ fixSuggestions[index].validation }}</p>
                      </section>
                    </div>
                    <p class="mt-4 border-t border-emerald-200 pt-3 text-xs text-slate-500">
                      Vérifiez la proposition dans son contexte : le fichier complet n’est pas conservé et aucun fichier n’est modifié automatiquement.
                      Après correction, relancez l’audit sur le dossier mis à jour ou sur le commit GitHub publié; les rapports précédents restent inchangés.
                    </p>
                  </template>
                </section>
              </div>
            </li>
            <li v-if="!shown.length" class="py-8 text-center text-sm text-slate-500">Aucun constat ne correspond aux filtres.</li>
          </ul>
        </article>

        <aside class="space-y-4">
          <section class="surface-card p-5" aria-labelledby="priority-title">
            <p class="eyebrow">À traiter d’abord</p>
            <h2 id="priority-title" class="section-title">Fichiers prioritaires</h2>
            <ul v-if="files.length" class="mt-3 space-y-1">
              <li v-for="file in files" :key="file.file">
                <button type="button" class="priority-row" :aria-pressed="filters.file === file.file"
                  @click="filters.file = filters.file === file.file ? '' : file.file">
                  <span class="min-w-0 flex-1 truncate font-mono text-xs">{{ file.file }}</span>
                  <span class="shrink-0 text-xs text-slate-500">{{ file.critical }} crit. · {{ file.major }} maj.</span>
                </button>
              </li>
            </ul>
            <p v-else class="mt-3 text-sm text-slate-500">Aucun fichier avec constat.</p>
          </section>

          <section class="surface-card p-5" aria-labelledby="compare-title">
            <p class="eyebrow">Dans le temps</p>
            <h2 id="compare-title" class="section-title">Évolution du projet</h2>
            <p v-if="comparisonError" role="alert" class="mt-3 text-sm text-red-800">{{ comparisonError }}</p>
            <template v-else-if="comparison">
              <label for="comparison" class="field-label mt-4 block">Comparer avec</label>
              <select id="comparison" v-model="comparisonId" class="field select-field mt-1.5">
                <option v-for="run in projectRuns" :key="run.id" :value="run.id">{{ auditLabel(run) }}</option>
              </select>
              <div class="mt-4 grid grid-cols-3 gap-2 text-center">
                <div class="diff-tile"><strong>{{ diff.fixed }}</strong><span>corrigés</span></div>
                <div class="diff-tile"><strong>{{ diff.added }}</strong><span>nouveaux</span></div>
                <div class="diff-tile"><strong>{{ diff.kept }}</strong><span>persistants</span></div>
              </div>
            </template>
            <p v-else class="mt-3 text-sm text-slate-600">Un autre audit de ce projet sera nécessaire pour afficher son évolution.</p>
          </section>
        </aside>
      </section>
    </template>
  </div>
</template>
