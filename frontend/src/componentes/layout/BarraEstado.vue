<script setup lang="ts">
// Versión con la que se construyó esta aplicación (`VITE_VERSION_APP`, la
// etiqueta de la release que se despliega). Siempre coincide con el código que
// se está ejecutando. Un build sin versión (p. ej. el servidor de desarrollo)
// muestra "dev".
const versionBuild = (import.meta.env.VITE_VERSION_APP ?? '').trim().replace(/^v/, '')
const texto = versionBuild === '' ? 'dev' : `v${versionBuild}`
</script>

<template>
  <footer
    class="bg-card border-border fixed inset-x-0 bottom-0 z-40 flex h-9 items-center justify-end gap-1 border-t px-3 text-xs"
  >
    <span class="text-muted-foreground">{{ texto }}</span>
  </footer>
</template>
