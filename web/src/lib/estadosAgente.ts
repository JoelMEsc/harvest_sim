interface InfoEstadoAgente {
  bg: string
  etiqueta: string
}

/**
 * Paleta de 13 estados reales de harvest_sim + compatibilidad con alias previos.
 * Coherencia semántica:
 * - Verdes / teal: cosecha y recepción en marcha
 * - Ámbar / rojo: espera y saturación
 * - Morado / fucsia: transferencia y descarga
 * - Azules diferenciados (cian, cielo, cobalto, índigo): traslados
 * - Grises diferenciados: base, fin y desconocido
 */
const COLORES_ESTADO: Record<string, InfoEstadoAgente> = {
  // 13 estados canónicos
  COSECHANDO: { bg: '#16a34a', etiqueta: 'Cosechando' },
  RECIBIENDO_EN_MARCHA: { bg: '#0d9488', etiqueta: 'Recibiendo en marcha' },
  LLENA_ESPERANDO: { bg: '#dc2626', etiqueta: 'Llena esperando' },
  ESPERANDO_TRANSFERENCIA: { bg: '#f59e0b', etiqueta: 'Esperando transferencia' },
  TRANSFIRIENDO: { bg: '#7c3aed', etiqueta: 'Transfiriendo' },
  DESCARGANDO: { bg: '#c026d3', etiqueta: 'Descargando' },
  YENDO_A_CAMPO: { bg: '#06b6d4', etiqueta: 'Yendo a campo' },
  YENDO_A_COSECHADORA: { bg: '#0284c7', etiqueta: 'Yendo a cosechadora' },
  YENDO_A_BODEGA: { bg: '#1d4ed8', etiqueta: 'Yendo a bodega' },
  REGRESANDO_A_BASE: { bg: '#4f46e5', etiqueta: 'Regresando a base' },
  EN_BASE: { bg: '#94a3b8', etiqueta: 'En base' },
  FIN: { bg: '#475569', etiqueta: 'Fin' },
  '?': { bg: '#a8a29e', etiqueta: 'Desconocido' },

  // Alias de compatibilidad (muestras/versiones previas)
  ESPERANDO_CARRO: { bg: '#dc2626', etiqueta: 'Esperando carro' },
  ESPERANDO: { bg: '#f59e0b', etiqueta: 'Esperando' },
  BLOQUEADO: { bg: '#991b1b', etiqueta: 'Bloqueado' },
  MOVIENDOSE: { bg: '#06b6d4', etiqueta: 'Moviéndose' },
  RECIBIENDO_GRANO: { bg: '#7c3aed', etiqueta: 'Recibiendo grano' },
  DEPOSITANDO: { bg: '#c026d3', etiqueta: 'Depositando' },
  EN_ESPERA: { bg: '#94a3b8', etiqueta: 'En espera' },
  INACTIVO: { bg: '#94a3b8', etiqueta: 'Inactivo' },
  TERMINADO: { bg: '#475569', etiqueta: 'Terminado' },
}

const PALETA_FALLBACK = [
  '#0891b2',
  '#ca8a04',
  '#ea580c',
  '#059669',
  '#9333ea',
  '#be123c',
]

export function colorEstadoAgente(estado: string): string {
  const clave = estado.trim().toUpperCase()
  if (COLORES_ESTADO[clave]) return COLORES_ESTADO[clave].bg
  if (clave === '' || clave === '?') return COLORES_ESTADO['?'].bg
  if (clave.includes('COSECH')) return COLORES_ESTADO.COSECHANDO.bg
  if (clave.includes('MARCHA')) return COLORES_ESTADO.RECIBIENDO_EN_MARCHA.bg
  if (clave.includes('LLENA')) return COLORES_ESTADO.LLENA_ESPERANDO.bg
  if (clave.includes('TRANSF')) return COLORES_ESTADO.TRANSFIRIENDO.bg
  if (clave.includes('DESCARG') || clave.includes('DEPOS')) {
    return COLORES_ESTADO.DESCARGANDO.bg
  }
  if (clave.includes('ESPER') || clave.includes('OCIOS')) {
    return COLORES_ESTADO.ESPERANDO_TRANSFERENCIA.bg
  }
  if (clave.includes('BODEGA')) return COLORES_ESTADO.YENDO_A_BODEGA.bg
  if (clave.includes('BASE')) return COLORES_ESTADO.EN_BASE.bg
  if (clave.includes('FIN') || clave.includes('TERM')) return COLORES_ESTADO.FIN.bg
  let hash = 0
  for (let i = 0; i < clave.length; i++) {
    hash = (hash * 31 + clave.charCodeAt(i)) >>> 0
  }
  return PALETA_FALLBACK[hash % PALETA_FALLBACK.length]
}

export function etiquetaEstadoAgente(estado: string): string {
  const clave = estado.trim().toUpperCase()
  if (COLORES_ESTADO[clave]) return COLORES_ESTADO[clave].etiqueta
  if (clave === '' || clave === '?') return COLORES_ESTADO['?'].etiqueta
  return estado
    .toLowerCase()
    .replace(/_/g, ' ')
    .replace(/^\w/, (c) => c.toUpperCase())
}
