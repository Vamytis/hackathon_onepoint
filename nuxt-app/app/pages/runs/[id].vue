<script setup lang="ts">
const id = useRoute().params.id as string
const { data, error, refresh } = await useFetch<RunDetail>(`/api/runs/${id}`)

let timer: ReturnType<typeof setInterval>
onMounted(() => { timer = setInterval(() => { if (data.value?.meta.status === 'running') refresh() }, 2000) })
onBeforeUnmount(() => clearInterval(timer))

const f = reactive({ axe: '', sev: '', q: '' })
const findings = computed(() => data.value?.report?.findings ?? [])
const shown = computed(() => findings.value.filter(x =>
  (!f.axe || x.axe === f.axe) && (!f.sev || x.severite === f.sev) &&
  (!f.q || `${x.titre} ${x.fichier} ${x.extrait}`.toLowerCase().includes(f.q.toLowerCase()))))
const count = (axe: string, sev?: string) => findings.value.filter(x => x.axe === axe && (!sev || x.severite === sev)).length
const pct = (axe: string, sev: string) => `${count(axe) ? (count(axe, sev) / count(axe)) * 100 : 0}%`
</script>

<template>
  <p v-if="error" role="alert">Audit introuvable. <NuxtLink to="/" class="underline">Retour à l'accueil</NuxtLink></p>
  <div v-else-if="data">
    <NuxtLink to="/" class="text-sm text-brand underline">Tous les audits</NuxtLink>
    <div class="mt-2 flex flex-wrap items-center justify-between gap-3">
      <h1 class="text-2xl font-semibold">{{ repoName(data.meta.repo) }}</h1>
      <div class="flex items-center gap-3">
        <span :class="['badge', STATUS_UI[data.meta.status]?.cls]">{{ STATUS_UI[data.meta.status]?.label }}</span>
        <a v-if="data.report" :href="`/api/runs/${id}/markdown`" download class="btn">Télécharger le rapport .md</a>
      </div>
    </div>

    <section v-if="!data.report" class="mt-6" aria-labelledby="log">
      <h2 id="log" class="text-lg font-semibold">Journal de l'agent</h2>
      <p v-if="data.meta.status === 'running'" role="status" class="mt-1 text-sm text-slate-700">Analyse en cours, la page se met à jour toute seule.</p>
      <p v-else role="alert" class="mt-1 text-sm text-red-800">L'audit s'est arrêté sans produire de rapport. Consultez le journal.</p>
      <pre class="mt-3 max-h-96 overflow-auto rounded-md bg-slate-900 p-4 text-xs text-slate-100">{{ data.log || 'En attente de la première ligne…' }}</pre>
    </section>

    <template v-else>
      <section class="mt-6" aria-labelledby="sum">
        <h2 id="sum" class="text-lg font-semibold">{{ findings.length }} mauvaises pratiques détectées</h2>
        <p class="text-sm text-slate-600">{{ data.report.meta.files }} fichiers analysés, méthode : {{ data.report.meta.model }} ({{ data.report.meta.calls }} appel(s) modèle)</p>
        <div class="mt-4 grid gap-4 sm:grid-cols-3">
          <div v-for="a in data.meta.axes" :key="a" class="border-t-4 border-brand bg-white p-4">
            <h3 class="text-sm font-medium">{{ axeLabel(a) }}</h3>
            <p class="text-3xl font-semibold">{{ count(a) }}</p>
            <div class="mt-2 flex h-2 overflow-hidden rounded bg-slate-200" aria-hidden="true">
              <div v-for="s in SEVERITIES" :key="s" :class="SEV_BAR[s]" :style="{ width: pct(a, s) }" />
            </div>
            <ul class="mt-2 flex flex-wrap gap-1">
              <li v-for="s in SEVERITIES" :key="s" :class="['badge', SEV_BADGE[s]]">{{ count(a, s) }} {{ s }}</li>
            </ul>
          </div>
        </div>
      </section>

      <section v-if="data.report.meta.review" class="mt-8 bg-white p-4" aria-labelledby="qc">
        <h2 id="qc" class="text-lg font-semibold">Contrôle qualité du rapport</h2>
        <p class="text-sm text-slate-600">
          {{ data.report.meta.review.bruts }} constats bruts, {{ data.report.meta.review.final }} retenus après garde-fous
          et {{ data.report.meta.review.tours_relecture }} tour(s) de relecture IA.
        </p>
        <dl class="mt-3 grid grid-cols-2 gap-3 text-sm sm:grid-cols-5">
          <div><dt class="text-slate-600">Rejetés (garde-fous)</dt><dd class="text-xl font-semibold">{{ data.report.meta.review.rejetes_garde_fou }}</dd></div>
          <div><dt class="text-slate-600">Rejetés (relecture IA)</dt><dd class="text-xl font-semibold">{{ data.report.meta.review.rejetes_relecture }}</dd></div>
          <div><dt class="text-slate-600">Doublons supprimés</dt><dd class="text-xl font-semibold">{{ data.report.meta.review.doublons_supprimes }}</dd></div>
          <div><dt class="text-slate-600">Reclassés</dt><dd class="text-xl font-semibold">{{ data.report.meta.review.reclasses }}</dd></div>
          <div><dt class="text-slate-600">Corrections réécrites</dt><dd class="text-xl font-semibold">{{ data.report.meta.review.corrections_reecrites }}</dd></div>
        </dl>
        <details v-if="data.report.meta.review.problemes_residuels.length" class="mt-3 text-sm">
          <summary class="cursor-pointer">{{ data.report.meta.review.problemes_residuels.length }} défaut(s) résiduel(s) à vérifier à la main</summary>
          <ul class="mt-2 list-disc pl-5">
            <li v-for="(p, k) in data.report.meta.review.problemes_residuels" :key="k">{{ p }}</li>
          </ul>
        </details>
      </section>

      <section class="mt-10" aria-labelledby="list">
        <h2 id="list" class="text-lg font-semibold">Détail</h2>
        <form class="mt-3 flex flex-wrap items-end gap-3" @submit.prevent>
          <div>
            <label for="fa" class="block text-sm">Axe</label>
            <select id="fa" v-model="f.axe" class="field">
              <option value="">Tous</option>
              <option v-for="a in AXES_UI" :key="a.key" :value="a.key">{{ a.label }}</option>
            </select>
          </div>
          <div>
            <label for="fs" class="block text-sm">Sévérité</label>
            <select id="fs" v-model="f.sev" class="field">
              <option value="">Toutes</option>
              <option v-for="s in SEVERITIES" :key="s" :value="s">{{ s }}</option>
            </select>
          </div>
          <div class="grow">
            <label for="fq" class="block text-sm">Recherche</label>
            <input id="fq" v-model="f.q" type="search" class="field" placeholder="titre, fichier, extrait" />
          </div>
        </form>
        <p class="mt-3 text-sm text-slate-700" aria-live="polite">{{ shown.length }} résultat(s)</p>
        <ul class="mt-2 space-y-3">
          <li v-for="(x, i) in shown" :key="i" class="flex bg-white">
            <span :class="['w-1.5 shrink-0', SEV_BAR[x.severite]]" aria-hidden="true" />
            <div class="min-w-0 p-4">
              <p class="flex flex-wrap items-center gap-2">
                <span :class="['badge', SEV_BADGE[x.severite]]">{{ x.severite }}</span>
                <span class="text-xs text-slate-600">{{ axeLabel(x.axe) }}</span>
              </p>
              <h3 class="mt-2 font-medium">{{ x.titre }}</h3>
              <p class="font-mono text-xs text-slate-600">{{ x.fichier }}<template v-if="x.ligne">:{{ x.ligne }}</template></p>
              <code v-if="x.extrait" class="mt-2 block overflow-x-auto rounded bg-slate-100 px-2 py-1 text-xs">{{ x.extrait }}</code>
              <p class="mt-2 text-sm"><strong>Correction :</strong> {{ x.correction }}</p>
              <p class="mt-1 text-xs text-slate-600">Détecté par {{ x.source }}<template v-if="x.revue"> · {{ x.revue }}</template></p>
            </div>
          </li>
        </ul>
      </section>
    </template>
  </div>
</template>
