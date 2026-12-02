const COLORES_ESTADO: Record<string, { bg: string; etiqueta: string }> = {
  COSECHANDO: { bg: '#4d7c0f', etiqueta: 'Cosechando' },
  DESCARGANDO: { bg: '#d97706', etiqueta: 'Descargando' },
  ESPERANDO_CARRO: { bg: '#dc2626', etiqueta: 'Esperando carro' },
  ESPERANDO: { bg: '#dc2626', etiqueta: 'Esperando' },
  BLOQUEADO: { bg: '#991b1b', etiqueta: 'Bloqueado' },
  MOVIENDOSE: { bg: '#65a30d', etiqueta: 'Moviéndose' },
  YENDO_A_COSECHADORA: { bg: '#0284c7', etiqueta: 'Yendo a cosechadora' },
  RECIBIENDO_GRANO: { bg: '#f59e0b', etiqueta: 'Recibiendo grano' },
  YENDO_A_BODEGA: { bg: '#2563eb', etiqueta: 'Yendo a bodega' },
  DEPOSITANDO: { bg: '#0d9488', etiqueta: 'Depositando' },
  EN_ESPERA: { bg: '#94a3b8', etiqueta: 'En espera' },
  INACTIVO: { bg: '#a8a29e', etiqueta: 'Inactivo' },
  TERMINADO: { bg: '#57534e', etiqueta: 'Terminado' },
}

const PALETA_FALLBACK = [
  '#4f46e5',
  '#0891b2',
  '#ca8a04',
  '#c026d3',
  '#ea580c',
  '#059669',
]

export function colorEstadoAgente(estado: string): string {
  const clave = estado.toUpperCase()
  if (COLORES_ESTADO[clave]) return COLORES_ESTADO[clave].bg
  if (clave.includes('COSECH')) return '#4d7c0f'
  if (clave.includes('DESCARG') || clave.includes('RECIB')) return '#d97706'
  if (clave.includes('ESPER') || clave.includes('OCIOS')) return '#dc2626'
  if (clave.includes('BODEGA') || clave.includes('DEPOS')) return '#2563eb'
  let hash = 0
  for (let i = 0; i < clave.length; i++) {
    hash = (hash * 31 + clave.charCodeAt(i)) >>> 0
  }
  return PALETA_FALLBACK[hash % PALETA_FALLBACK.length]
}

export function etiquetaEstadoAgente(estado: string): string {
  const clave = estado.toUpperCase()
  if (COLORES_ESTADO[clave]) return COLORES_ESTADO[clave].etiqueta
  return estado
    .toLowerCase()
    .replace(/_/g, ' ')
    .replace(/^\w/, (c) => c.toUpperCase())
}
