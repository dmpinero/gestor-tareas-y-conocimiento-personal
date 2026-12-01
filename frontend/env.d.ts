/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_URL_BASE_API: string
  /** Versión de la release con la que se construye (vacía en desarrollo). */
  readonly VITE_VERSION_APP?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
