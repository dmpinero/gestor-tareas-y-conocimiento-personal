// El historial de cambios de la aplicación se lee en vivo desde la API pública
// de GitHub (el repositorio es público, no requiere token), sin depender de que
// el pipeline de release pueda escribir de vuelta en la rama protegida `main`.
// La versión de la barra de estado no sale de aquí: es la del build
// (`VITE_VERSION_APP`), para que coincida con el código desplegado.
const REPOSITORIO = 'dmpinero/gestor-tareas-y-conocimiento-personal'
const URL_BASE = `https://api.github.com/repos/${REPOSITORIO}`

export interface ReleaseGitHub {
  tag_name: string
  name: string | null
  body: string | null
  published_at: string | null
  html_url: string
}

const RELEASES_POR_PAGINA = 100

export async function obtenerHistorialDeReleases(): Promise<ReleaseGitHub[]> {
  const releases: ReleaseGitHub[] = []
  let pagina = 1

  // La API de GitHub pagina (30 resultados por defecto, 100 como máximo);
  // sin recorrer todas las páginas, el historial se corta silenciosamente
  // en las releases más recientes en cuanto el repositorio supera ese límite.
  for (;;) {
    const respuesta = await fetch(
      `${URL_BASE}/releases?per_page=${RELEASES_POR_PAGINA}&page=${pagina}`,
    )
    if (!respuesta.ok) {
      throw new Error('No se pudo obtener el historial de cambios desde GitHub.')
    }
    const paginaReleases = (await respuesta.json()) as ReleaseGitHub[]
    releases.push(...paginaReleases)
    if (paginaReleases.length < RELEASES_POR_PAGINA) break
    pagina += 1
  }

  return releases
}
