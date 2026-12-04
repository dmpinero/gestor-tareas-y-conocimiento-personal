// Textos en español del diagrama de Gantt de SVAR.
//
// `@svar-ui/gantt-locales` 2.8.4 solo trae inglés y chino, y `@svar-ui/core-locales`
// no es una dependencia directa, así que la traducción es nuestra: los grupos `gantt` (diagrama, barra
// de herramientas, menú y editor), `core` y `calendar` (selector de fechas),
// `editor` y `grid`. Los componentes de SVAR leen los textos de lo que se
// proporciona con la clave "wx-i18n" (`provide`), un objeto con la misma forma
// que el `locale()` de `@svar-ui/lib-dom` (`getGroup`, `getRaw`, `extend`). Como
// esa librería no es una dependencia directa, se reproduce aquí.

type Palabras = Record<string, unknown>

export const PALABRAS_GANTT_ES = {
  lang: 'es-ES',
  gantt: {
    'Task name': 'Tarea',
    'Start date': 'Inicio',
    'Add task': 'Añadir tarea',
    Duration: 'Duración',
    Task: 'Tarea',
    Milestone: 'Hito',
    'Summary task': 'Tarea resumen',
    Resources: 'Recursos',
    WBS: 'EDT',
    Hours: 'Horas',
    Capacity: 'Capacidad',
    Save: 'Guardar',
    Delete: 'Eliminar',
    Name: 'Nombre',
    Description: 'Descripción',
    Type: 'Tipo',
    'End date': 'Fin',
    Progress: 'Progreso',
    Manual: 'Manual',
    Inactive: 'Inactiva',
    'Skip resource calendars': 'Omitir calendarios de recursos',
    Predecessors: 'Predecesoras',
    Successors: 'Sucesoras',
    'Add task name': 'Nombre de la tarea',
    'Add description': 'Descripción',
    'End-to-start': 'Fin a inicio',
    'Start-to-start': 'Inicio a inicio',
    'End-to-end': 'Fin a fin',
    'Start-to-end': 'Inicio a fin',
    'No links': 'Sin dependencias',
    'No assignments': 'Sin asignaciones',
    'No segments': 'Sin segmentos',
    'Add resource': 'Añadir recurso',
    Resource: 'Recurso',
    General: 'General',
    Scheduling: 'Planificación',
    Deadline: 'Fecha límite',
    None: 'Ninguna',
    'Start no earlier than': 'Empezar no antes de',
    'Start no later than': 'Empezar no después de',
    'Finish no earlier than': 'Terminar no antes de',
    'Finish no later than': 'Terminar no después de',
    'Must start on': 'Debe empezar el',
    'Must finish on': 'Debe terminar el',
    Constraint: 'Restricción',
    Links: 'Dependencias',
    Lag: 'Desfase',
    Segments: 'Segmentos',
    Ungrouped: 'Sin agrupar',
    Unassigned: 'Sin asignar',
    Unschedule: 'Sin planificar',
    Add: 'Añadir',
    'Child task': 'Subtarea',
    'Task above': 'Tarea encima',
    'Task below': 'Tarea debajo',
    'Convert to': 'Convertir en',
    Edit: 'Editar',
    Cut: 'Cortar',
    Copy: 'Copiar',
    Paste: 'Pegar',
    Move: 'Mover',
    Up: 'Arriba',
    Down: 'Abajo',
    Indent: 'Aumentar sangría',
    Outdent: 'Reducir sangría',
    Split: 'Dividir',
    Segment: 'Segmento',
    'New task': 'Nueva tarea',
    'Move up': 'Subir',
    'Move down': 'Bajar',
    Undo: 'Deshacer',
    Redo: 'Rehacer',
    Week: 'Semana',
    Q: 'Trimestre',
    Conflicts: 'Conflictos',
    'No conflicts found': 'No hay conflictos',
    'Link violation': 'Dependencia incumplida',
    'Constraint violation': 'Restricción incumplida',
    'From link': 'Por la dependencia',
    'Remove link': 'Quitar dependencia',
    'Move task': 'Mover tarea',
    'Remove constraint': 'Quitar restricción',
    // Formatos propios del diagrama (columnas y editor).
    dateFormat: '%d/%m/%Y',
  },
  core: {
    ok: 'Aceptar',
    cancel: 'Cancelar',
    select: 'Seleccionar',
    'No data': 'Sin datos',
    'Rows per page': 'Filas por página',
    'Total pages': 'Páginas',
  },
  calendar: {
    monthFull: [
      'enero',
      'febrero',
      'marzo',
      'abril',
      'mayo',
      'junio',
      'julio',
      'agosto',
      'septiembre',
      'octubre',
      'noviembre',
      'diciembre',
    ],
    monthShort: [
      'ene',
      'feb',
      'mar',
      'abr',
      'may',
      'jun',
      'jul',
      'ago',
      'sep',
      'oct',
      'nov',
      'dic',
    ],
    dayFull: ['domingo', 'lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado'],
    dayShort: ['dom', 'lun', 'mar', 'mié', 'jue', 'vie', 'sáb'],
    hours: 'Horas',
    minutes: 'Minutos',
    done: 'Hecho',
    clear: 'Borrar',
    today: 'Hoy',
    am: ['am', 'AM'],
    pm: ['pm', 'PM'],
    weekStart: 1,
    clockFormat: 24,
  },
  formats: {
    timeFormat: '%H:%i',
    dateFormat: '%d/%m/%Y',
    monthYearFormat: '%F %Y',
    yearFormat: '%Y',
  },
  editor: {
    'This field is required': 'Este campo es obligatorio',
    'Invalid value': 'Valor no válido',
    Yes: 'Sí',
    No: 'No',
    Save: 'Guardar',
    Cancel: 'Cancelar',
    'No data': 'Sin datos',
    'Add file': 'Añadir fichero',
    'Uploading...': 'Subiendo…',
    'Upload failed': 'Error al subir',
    'Delete file': 'Eliminar fichero',
  },
  grid: {
    'Add before': 'Añadir antes',
    'Add after': 'Añadir después',
    Copy: 'Copiar',
    Cut: 'Cortar',
    Paste: 'Pegar',
    Delete: 'Eliminar',
    'Sort asc': 'Orden ascendente',
    'Sort desc': 'Orden descendente',
    'Adjust width to': 'Ajustar ancho a',
    Header: 'Cabecera',
    Data: 'Datos',
    'Pin Left': 'Fijar a la izquierda',
    'Pin Right': 'Fijar a la derecha',
    Unpin: 'Soltar',
    'Move right': 'Mover a la derecha',
    'Move left': 'Mover a la izquierda',
    'Show columns': 'Mostrar columnas',
    'New row': 'Nueva fila',
    'Move up': 'Subir',
    'Move down': 'Bajar',
    Undo: 'Deshacer',
    Redo: 'Rehacer',
    selected: 'seleccionadas',
  },
}

export interface LocaleGantt {
  getGroup: (grupo: string) => (clave: string) => string
  getRaw: () => Palabras
  extend: (valores: Palabras | null | undefined, opcional?: boolean) => LocaleGantt
}

function esObjeto(valor: unknown): valor is Palabras {
  return !!valor && typeof valor === 'object' && !Array.isArray(valor)
}

/** Mezcla `b` sobre `a` (en profundidad, solo objetos planos). */
function mezclar(a: Palabras, b: Palabras): Palabras {
  for (const clave in b) {
    const destino = a[clave]
    const origen = b[clave]
    a[clave] = esObjeto(destino) && esObjeto(origen) ? mezclar({ ...destino }, origen) : origen
  }
  return a
}

function crearLocale(palabras: Palabras): LocaleGantt {
  return {
    getGroup(grupo) {
      const bloque = palabras[grupo]
      return (clave) => {
        const valor = esObjeto(bloque) ? bloque[clave] : undefined
        return typeof valor === 'string' && valor ? valor : clave
      }
    },
    getRaw() {
      return palabras
    },
    // `opcional`: los valores nuevos solo rellenan lo que falta (así el Gantt,
    // que extiende con sus textos en inglés, no pisa los nuestros).
    extend(valores, opcional) {
      if (!valores) return this
      return crearLocale(
        opcional ? mezclar({ ...valores }, palabras) : mezclar({ ...palabras }, valores),
      )
    },
  }
}

/** Locale español para proporcionar con `provide('wx-i18n', …)`. */
export function crearLocaleGantt(): LocaleGantt {
  return crearLocale(PALABRAS_GANTT_ES)
}
