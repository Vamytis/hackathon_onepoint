<template>
  <NuxtRouteAnnouncer />
  <div class="app-viewport">
    <a href="#main" class="skip-link">Aller au contenu</a>
    <div class="audit-frame">
      <div class="audit-content">
        <header class="app-header">
          <div class="header-inner">
            <div class="header-brand">
              <span class="brand-name">Audit<span>ify</span></span>
              <span class="brand-caption">Audits de code</span>
            </div>
          </div>
        </header>
        <main id="main" class="page-content">
          <NuxtPage />
        </main>
      </div>
    </div>
  </div>
</template>
