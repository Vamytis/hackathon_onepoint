<script setup lang="ts">
const form = reactive({ repo: '', axes: AXES_UI.map(a => a.key), model: 'ollama/qwen3.5:4b', noLlm: false })
const { data: runs } = await useFetch<RunSummary[]>('/api/runs', { default: () => [] })
const busy = ref(false)
const error = ref('')

async function submit() {
  busy.value = true
  error.value = ''
  try {
    const run = await $fetch<RunMeta>('/api/runs', { method: 'POST', body: form })
    await navigateTo(`/runs/${run.id}`)
  } catch (e: any) {
    error.value = e?.data?.statusMessage || 'Le lancement a échoué. Vérifiez le serveur.'
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="grid gap-10 md:grid-cols-[20rem_1fr]">
    <section aria-labelledby="new">
      <h1 id="new" class="text-xl font-semibold">Nouvel audit</h1>
      <form class="mt-4 space-y-4" @submit.prevent="submit">
        <div>
          <label for="repo" class="block text-sm font-medium">Dépôt à auditer</label>
          <input id="repo" v-model="form.repo" required class="field mt-1" placeholder="../audit-finale ou https://github.com/…" />
        </div>
        <fieldset>
          <legend class="text-sm font-medium">Axes</legend>
          <label v-for="a in AXES_UI" :key="a.key" class="mt-1 flex items-center gap-2 text-sm">
            <input v-model="form.axes" type="checkbox" :value="a.key" class="size-4 accent-emerald-800" /> {{ a.label }}
          </label>
        </fieldset>
        <label class="flex items-center gap-2 text-sm">
          <input v-model="form.noLlm" type="checkbox" class="size-4 accent-emerald-800" />
          Règles statiques seules (rapide, sans modèle)
        </label>
        <div>
          <label for="model" class="block text-sm font-medium">Modèle OpenCode</label>
          <input id="model" v-model="form.model" :disabled="form.noLlm" class="field mt-1" />
        </div>
        <p v-if="error" role="alert" class="text-sm text-red-800">{{ error }}</p>
        <button class="btn" :disabled="busy || !form.axes.length">{{ busy ? 'Lancement…' : "Lancer l'audit" }}</button>
      </form>
    </section>

    <section aria-labelledby="hist">
      <h2 id="hist" class="text-xl font-semibold">Audits précédents</h2>
      <p v-if="!runs.length" class="mt-4 text-sm text-slate-600">Aucun audit pour l'instant. Lancez-en un depuis le formulaire.</p>
      <ul v-else class="mt-4 divide-y divide-slate-300 border-y border-slate-300 bg-white">
        <li v-for="r in runs" :key="r.id">
          <NuxtLink :to="`/runs/${r.id}`" class="flex flex-wrap items-center justify-between gap-2 px-3 py-3 hover:bg-slate-50">
            <span>
              <span class="font-medium">{{ repoName(r.repo) }}</span>
              <span class="block text-xs text-slate-600">{{ fmtDate(r.startedAt) }}, {{ r.noLlm ? 'statique' : r.model }}</span>
            </span>
            <span class="flex items-center gap-3 text-sm">
              <span v-if="r.total !== null">{{ r.total }} problème(s)</span>
              <span :class="['badge', STATUS_UI[r.status]?.cls]">{{ STATUS_UI[r.status]?.label }}</span>
            </span>
          </NuxtLink>
        </li>
      </ul>
    </section>
  </div>
</template>
