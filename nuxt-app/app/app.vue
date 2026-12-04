<template>
  <NuxtRouteAnnouncer />
  <a href="#main" class="sr-only focus:not-sr-only focus:absolute focus:m-2 focus:bg-white focus:p-2">Aller au contenu</a>
  <header class="border-b border-slate-300 bg-white">
    <div class="mx-auto flex max-w-5xl items-baseline justify-between px-4 py-3">
      <NuxtLink to="/" class="text-lg font-semibold text-brand">Audit de dépôt</NuxtLink>
      <p class="text-sm text-slate-600">Accessibilité, sécurité et Green IT</p>
    </div>
  </header>
  <main id="main" class="mx-auto max-w-5xl px-4 py-8"><NuxtPage /></main>
</template>
