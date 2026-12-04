<script setup lang="ts">
const form = reactive({
  source: 'github' as 'github' | 'upload',
  repo: '',
  projectName: '',
  axes: AXES_UI.map(axis => axis.key),
  model: 'ollama/qwen3.5:4b',
  noLlm: false,
  ecoindexUrl: ''
})
const selectedFiles = ref<File[]>([])
const { data: runs, refresh } = await useFetch<RunSummary[]>('/api/runs', { default: () => [] })
const busy = ref(false)
const error = ref('')
const preferenceWarning = ref('')
const query = ref('')
const PREFERENCES_KEY = 'auditify.audit-preferences.v1'
let refreshTimer: ReturnType<typeof setInterval>

function restorePreferences() {
  try {
    const stored = localStorage.getItem(PREFERENCES_KEY)
    if (!stored) return
    const value = JSON.parse(stored) as Partial<typeof form>
    if (value.source === 'github' || value.source === 'upload') form.source = value.source
    if (typeof value.repo === 'string') form.repo = value.repo
    if (typeof value.projectName === 'string') form.projectName = value.projectName
    if (Array.isArray(value.axes)) {
      form.axes = value.axes.filter((axis): axis is string =>
        typeof axis === 'string' && AXES_UI.some(item => item.key === axis))
    }
    if (typeof value.model === 'string') form.model = value.model
    if (typeof value.noLlm === 'boolean') form.noLlm = value.noLlm
    if (typeof value.ecoindexUrl === 'string') form.ecoindexUrl = value.ecoindexUrl
  } catch {
    preferenceWarning.value = 'Les paramètres précédents n’ont pas pu être restaurés.'
  }
}

watch(form, () => {
  try {
    localStorage.setItem(PREFERENCES_KEY, JSON.stringify(form))
    preferenceWarning.value = ''
  } catch {
    preferenceWarning.value = 'Le navigateur ne permet pas de mémoriser les paramètres.'
  }
}, { deep: true })

onMounted(() => {
  restorePreferences()
  refreshTimer = setInterval(() => {
    if (runs.value?.some(run => run.status === 'running')) refresh()
  }, 3000)
})
onBeforeUnmount(() => clearInterval(refreshTimer))

const projects = computed(() => {
  const grouped = new Map<string, { key: string; name: string; runs: RunSummary[] }>()
  for (const run of runs.value ?? []) {
    const key = run.projectKey || repoName(run.repo).toLowerCase()
    const project = grouped.get(key) ?? { key, name: run.projectName || repoName(run.repo), runs: [] }
    project.runs.push(run)
    grouped.set(key, project)
  }
  return [...grouped.values()].sort((a, b) => b.runs[0].startedAt.localeCompare(a.runs[0].startedAt))
})
const visibleProjects = computed(() => projects.value.map(project => ({
  ...project,
  runs: project.runs.filter(run =>
    `${run.projectName || repoName(run.repo)} ${run.model}`.toLowerCase().includes(query.value.toLowerCase()))
})).filter(project => project.runs.length))
const totalFindings = computed(() => (runs.value ?? []).reduce((total, run) => total + (run.total ?? 0), 0))

function handleFiles(event: Event) {
  const input = event.target as HTMLInputElement
  selectedFiles.value = Array.from(input.files ?? [])
  const firstPath = (selectedFiles.value[0] as (File & { webkitRelativePath?: string }) | undefined)?.webkitRelativePath
  form.projectName = firstPath?.split('/')[0] || selectedFiles.value[0]?.name || ''
  error.value = ''
}

function errorMessage(error: unknown) {
  if (typeof error === 'object' && error !== null && 'data' in error) {
    const data = error.data
    if (typeof data === 'object' && data !== null && 'statusMessage' in data &&
      typeof data.statusMessage === 'string') return data.statusMessage
  }
  return 'Le lancement a échoué. Vérifiez la configuration du serveur.'
}

async function submit() {
  busy.value = true
  error.value = ''
  try {
    let run: RunMeta
    if (form.source === 'upload') {
      const body = new FormData()
      body.append('projectName', form.projectName.trim())
      body.append('axes', JSON.stringify(form.axes))
      body.append('model', form.model)
      body.append('noLlm', String(form.noLlm))
      body.append('ecoindexUrl', form.ecoindexUrl)
      for (const file of selectedFiles.value) {
        const path = (file as File & { webkitRelativePath?: string }).webkitRelativePath || file.name
        body.append('files', file, file.name)
        body.append('paths', path)
      }
      run = await $fetch<RunMeta>('/api/runs', { method: 'POST', body })
    } else {
      run = await $fetch<RunMeta>('/api/runs', {
        method: 'POST',
        body: {
          ...form,
          repo: form.repo.trim(),
          projectName: form.projectName.trim() || repoName(form.repo)
        }
      })
    }
    await refresh()
    await navigateTo(`/runs/${run.id}`)
  } catch (caught) {
    error.value = errorMessage(caught)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="space-y-7">
    <header class="flex flex-wrap items-end justify-between gap-4">
      <div>
        <p class="eyebrow">Espace de travail</p>
        <h1 class="page-title">Vos audits, au même endroit.</h1>
        <p class="mt-2 max-w-2xl text-sm text-slate-600">Analysez un dépôt, suivez ses constats et comparez ses rapports dans le temps.</p>
      </div>
      <div class="flex flex-wrap gap-3">
        <div class="stat-chip"><span>{{ runs?.length ?? 0 }}</span> audits</div>
        <div class="stat-chip"><span>{{ totalFindings }}</span> constats</div>
      </div>
    </header>

    <div class="grid items-start gap-6 xl:grid-cols-[minmax(19rem,0.8fr)_minmax(0,1.5fr)]">
      <section class="surface-card p-5 sm:p-6" aria-labelledby="new-audit">
        <div class="mb-5 flex items-start justify-between gap-4">
          <div>
            <p class="eyebrow">Démarrer</p>
            <h2 id="new-audit" class="section-title">Nouvel audit</h2>
          </div>
          <span class="icon-badge" aria-hidden="true">+</span>
        </div>

        <div class="mb-5 grid grid-cols-2 gap-2 rounded-xl bg-slate-100 p-1" role="group" aria-label="Source du projet">
          <button type="button" class="source-tab" :aria-pressed="form.source === 'github'" @click="form.source = 'github'">
            Lien GitHub
          </button>
          <button type="button" class="source-tab" :aria-pressed="form.source === 'upload'" @click="form.source = 'upload'">
            Dossier local
          </button>
        </div>

        <form class="space-y-5" @submit.prevent="submit">
          <div>
            <label for="project-name" class="field-label">Nom du projet <span class="font-normal text-slate-500">— facultatif</span></label>
            <input id="project-name" v-model="form.projectName" type="text" maxlength="80" class="field mt-1.5"
              :placeholder="form.source === 'github' ? repoName(form.repo || 'mon-projet') : 'Nom du dossier sélectionné'" />
            <p class="field-help">Utilisez le même nom pour regrouper les imports GitHub et dossier local d’un même projet.</p>
          </div>

          <div v-if="form.source === 'github'">
            <label for="repo" class="field-label">Dépôt GitHub</label>
            <input id="repo" v-model="form.repo" required type="url" class="field mt-1.5"
              placeholder="https://github.com/organisation/projet" />
            <p class="field-help">Dépôt public au format HTTPS.</p>
          </div>

          <div v-else>
            <label for="folder" class="field-label">Dossier du projet</label>
            <input id="folder" type="file" webkitdirectory multiple class="sr-only"
              @change="handleFiles" />
            <label for="folder" class="upload-zone mt-1.5">
              <span class="upload-icon" aria-hidden="true">↑</span>
              <span class="font-semibold">{{ selectedFiles.length ? form.projectName : 'Choisir un dossier' }}</span>
              <span class="text-xs text-slate-500">
                {{ selectedFiles.length ? `${selectedFiles.length} fichier(s) sélectionné(s)` : 'Le dossier reste temporaire pendant l’analyse' }}
              </span>
            </label>
            <p class="field-help">Maximum 30 Mo et 3 000 fichiers. Les sources sont supprimées après l’audit.</p>
          </div>

          <div>
            <label for="ecoindex-url" class="field-label">URL du site à mesurer <span class="font-normal text-slate-500">— facultatif</span></label>
            <input id="ecoindex-url" v-model="form.ecoindexUrl" type="url" class="field mt-1.5"
              placeholder="https://mon-site.fr" />
            <p class="field-help">EcoIndex mesure le site publié, pas le dépôt de code.</p>
          </div>

          <fieldset>
            <legend class="field-label">Axes d’audit</legend>
            <div class="mt-2 grid grid-cols-1 gap-2 sm:grid-cols-3 xl:grid-cols-1 2xl:grid-cols-3">
              <label v-for="axis in AXES_UI" :key="axis.key" class="check-card">
                <input v-model="form.axes" type="checkbox" :value="axis.key" />
                <span>{{ axis.label }}</span>
              </label>
            </div>
          </fieldset>

          <details class="advanced-settings">
            <summary>Options avancées</summary>
            <div class="mt-3 space-y-3">
              <label class="flex items-center gap-2 text-sm">
                <input v-model="form.noLlm" type="checkbox" />
                Règles statiques seules, sans modèle IA
              </label>
              <div>
                <label for="model" class="field-label">Modèle OpenCode</label>
                <input id="model" v-model="form.model" :disabled="form.noLlm" class="field mt-1.5" />
              </div>
            </div>
          </details>

          <p v-if="preferenceWarning" role="status" class="text-xs text-amber-800">{{ preferenceWarning }}</p>
          <p v-if="error" role="alert" class="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-800">{{ error }}</p>
          <button class="btn w-full justify-center" :disabled="busy || !form.axes.length || (form.source === 'upload' && !selectedFiles.length)">
            {{ busy ? 'Préparation de l’audit…' : 'Lancer l’audit' }}
          </button>
        </form>
      </section>

      <section class="space-y-5" aria-labelledby="projects-heading">
        <div class="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p class="eyebrow">Historique</p>
            <h2 id="projects-heading" class="section-title">Projets & rapports</h2>
          </div>
          <label class="sr-only" for="history-search">Rechercher un projet ou un rapport</label>
          <input id="history-search" v-model="query" type="search" class="field max-w-xs"
            placeholder="Rechercher un projet…" />
        </div>

        <div v-if="!runs?.length" class="surface-card empty-state">
          <span class="icon-badge mx-auto" aria-hidden="true">↗</span>
          <h3 class="mt-4 font-semibold">Votre espace est prêt</h3>
          <p class="mt-1 text-sm text-slate-600">Lancez un audit : ses rapports seront automatiquement classés dans le dossier du projet.</p>
        </div>

        <div v-else class="space-y-3">
          <details v-for="project in visibleProjects" :key="project.key" class="project-group" open>
            <summary class="project-heading">
              <span class="project-folder" aria-hidden="true">▰</span>
              <span class="min-w-0 flex-1">
                <span class="block truncate font-semibold">{{ project.name }}</span>
                <span class="block text-xs text-slate-500">{{ project.runs.length }} rapport(s)</span>
              </span>
              <span class="text-xs text-slate-500">▾</span>
            </summary>
            <ul class="divide-y divide-slate-100">
              <li v-for="run in project.runs" :key="run.id">
                <NuxtLink :to="`/runs/${run.id}`" class="run-row">
                  <span class="min-w-0 flex-1">
                    <span class="block truncate text-sm font-medium">{{ fmtDate(run.startedAt) }}</span>
                    <span class="mt-1 block truncate text-xs text-slate-500">
                      {{ run.noLlm ? 'Règles statiques' : `IA · ${run.model}` }}
                      <template v-if="run.total !== null"> · {{ run.total }} constat(s)</template>
                    </span>
                  </span>
                  <span :class="['badge', STATUS_UI[run.status]?.cls]">{{ STATUS_UI[run.status]?.label }}</span>
                  <span class="text-slate-400" aria-hidden="true">→</span>
                </NuxtLink>
              </li>
            </ul>
          </details>
          <p v-if="!visibleProjects.length" class="surface-card p-5 text-sm text-slate-600">Aucun projet ne correspond à cette recherche.</p>
        </div>
      </section>
    </div>
  </div>
</template>
