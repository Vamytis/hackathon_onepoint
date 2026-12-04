<template>
  <NuxtRouteAnnouncer />
  <a href="#main" class="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:m-3 focus:rounded-lg focus:bg-white focus:p-3">
    Aller au contenu
  </a>
  <div class="min-h-screen">
    <header class="app-header">
      <div class="mx-auto flex max-w-[1480px] items-center justify-between gap-4 px-4 py-3 sm:px-7">
        <NuxtLink to="/" class="flex min-w-0 items-center gap-3 no-underline">
          <span class="brand-mark" aria-hidden="true">A</span>
          <span class="min-w-0">
            <span class="brand-name">Auditify</span>
            <span class="brand-caption">Audits de code et impact web</span>
          </span>
        </NuxtLink>
        <span class="hidden text-xs font-medium text-slate-500 sm:block">Espace d’audit</span>
      </div>
    </header>
    <main id="main" class="mx-auto max-w-[1480px] px-4 py-7 sm:px-7 sm:py-9">
      <NuxtPage />
    </main>
  </div>
</template>
