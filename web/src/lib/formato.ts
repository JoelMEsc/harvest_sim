import type { Estrategia } from '@/types/datos'

const nfEntero = new Intl.NumberFormat('es-MX', {
  maximumFractionDigits: 0,
})

const nfDecimal1 = new Intl.NumberFormat('es-MX', {
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
})

const nfDecimal2 = new Intl.NumberFormat('es-MX', {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})

const nfMoneda = new Intl.NumberFormat('es-MX', {
  style: 'currency',
  currency: 'MXN',
  maximumFractionDigits: 0,
})

const nfFechaCorta = new Intl.DateTimeFormat('es-MX', {
  dateStyle: 'medium',
  timeStyle: 'short',
})

const nfHora = new Intl.DateTimeFormat('es-MX', {
  timeStyle: 'medium',
})

export function formatoEntero(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return '—'
  return nfEntero.format(v)
}

export function formatoDecimal(
  v: number | null | undefined,
  decimales: 1 | 2 = 1,
): string {
  if (v == null || !Number.isFinite(v)) return '—'
  return decimales === 2 ? nfDecimal2.format(v) : nfDecimal1.format(v)
}

export function formatoPorcentaje(
  v: number | null | undefined,
  decimales: 1 | 2 = 1,
): string {
  if (v == null || !Number.isFinite(v)) return '—'
  return `${formatoDecimal(v, decimales)} %`
}

/** Formatea una fracción 0–1 (p. ej. 0.6) como porcentaje (60.0 %). */
export function formatoFraccionPorcentaje(
  v: number | null | undefined,
  decimales: 1 | 2 = 1,
): string {
  if (v == null || !Number.isFinite(v)) return '—'
  return formatoPorcentaje(v * 100, decimales)
}

/** Formatea una duración en segundos como h:mm (p. ej. 2:05 h). */
export function formatoDuracionHM(segundos: number | null | undefined): string {
  if (segundos == null || !Number.isFinite(segundos) || segundos < 0) return '—'
  const totalMin = Math.round(segundos / 60)
  const h = Math.floor(totalMin / 60)
  const m = totalMin % 60
  return `${h}:${String(m).padStart(2, '0')} h`
}

/** Formatea una duración dada en horas como h:mm h (p. ej. 2.5 → "2:30 h"). */
export function formatoHoras(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return '—'
  return formatoDuracionHM(v * 3600)
}

/** Formatea ticks, añadiendo (h:mm h) si se conoce segundos_por_tick. */
export function formatoTicks(
  ticks: number | null | undefined,
  segundosPorTick?: number | null,
): string {
  if (ticks == null || !Number.isFinite(ticks)) return '—'
  const base = Number.isInteger(ticks)
    ? `${formatoEntero(ticks)} ticks`
    : `${formatoDecimal(ticks, 1)} ticks`
  if (segundosPorTick != null && segundosPorTick > 0) {
    return `${base} (${formatoDuracionHM(ticks * segundosPorTick)})`
  }
  return base
}

/** Devuelve solo la parte de tiempo real h:mm a partir de ticks y segundos_por_tick. */
export function tiempoRealDeTicks(
  ticks: number | null | undefined,
  segundosPorTick?: number | null,
): string | null {
  if (
    ticks == null ||
    !Number.isFinite(ticks) ||
    segundosPorTick == null ||
    segundosPorTick <= 0
  ) {
    return null
  }
  return formatoDuracionHM(ticks * segundosPorTick)
}

export function formatoRelojCampo(segundos: number | null | undefined): string {
  if (segundos == null || !Number.isFinite(segundos) || segundos < 0) {
    return '00:00:00'
  }
  const total = Math.floor(segundos)
  const h = Math.floor(total / 3600)
  const m = Math.floor((total % 3600) / 60)
  const s = total % 60
  return [h, m, s].map((n) => String(n).padStart(2, '0')).join(':')
}

export function formatoToneladas(
  v: number | null | undefined,
  decimales?: 1 | 2,
): string {
  if (v == null || !Number.isFinite(v)) return '—'
  const d: 1 | 2 = decimales ?? (Math.abs(v) < 10 ? 2 : 1)
  return `${formatoDecimal(v, d)} t`
}

/**
 * Grano: en escenarios 2.5 (`esReal === true`, con `mundo.segundos_por_tick`) viene en kg → toneladas ("t");
 * en escenarios A–G sin escala real son unidades de grano.
 */
export function formatoGrano(
  v: number | null | undefined,
  esReal: boolean,
  compacto = false,
): string {
  if (v == null || !Number.isFinite(v)) return '—'
  if (esReal) {
    return formatoToneladas(v / 1000)
  }
  return compacto
    ? `${formatoEntero(v)} u.`
    : `${formatoEntero(v)} unidades de grano`
}

export function formatoHectareas(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return '—'
  return `${formatoDecimal(v, 1)} ha`
}

export function formatoMXN(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return '—'
  return nfMoneda.format(v)
}

export function formatoFecha(iso: string | null | undefined): string {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return nfFechaCorta.format(d)
}

export function formatoHora(iso: string | null | undefined): string {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return nfHora.format(d)
}

export function formatoTiempoRelativo(iso: string | null | undefined): string {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  const diffS = Math.round((Date.now() - d.getTime()) / 1000)
  if (Math.abs(diffS) < 60) return 'hace unos segundos'
  const diffM = Math.round(diffS / 60)
  if (Math.abs(diffM) < 60) return `hace ${Math.abs(diffM)} min`
  const diffH = Math.round(diffM / 60)
  if (Math.abs(diffH) < 24) return `hace ${Math.abs(diffH)} h`
  const diffD = Math.round(diffH / 24)
  if (Math.abs(diffD) < 30) return `hace ${Math.abs(diffD)} d`
  return nfFechaCorta.format(d)
}

export const ETIQUETA_ESTRATEGIA: Record<string, string> = {
  base: 'Base (reactiva)',
  subasta: 'Subasta',
  anticipada: 'Anticipada',
  anticipada_plus: 'Anticipada+',
  qlearning: 'Q-Learning',
  sarsa: 'SARSA',
}

export function etiquetaEstrategia(e: Estrategia | string): string {
  return ETIQUETA_ESTRATEGIA[e] ?? e
}

export const ETIQUETA_GRUPO: Record<string, string> = {
  principal: 'Principal',
  estudio: 'Estudio',
  prueba: 'Prueba',
  campo: 'Campo nuevo',
  sesion: 'Sesión en vivo',
}

export function etiquetaGrupo(g: string): string {
  return ETIQUETA_GRUPO[g] ?? g
}

export const METRICAS_MENOR_ES_MEJOR = new Set<string>([
  'tiempo_completacion',
  'tiempo_completacion_h',
  'tick_fin_cosecha',
  'tiempo_ocioso_cosechadora',
  'tiempo_ocioso_total',
  'tiempo_ocioso_total_h',
  'tiempo_transfiriendo',
  'porcentaje_ocioso',
  'espera_promedio_por_ciclo',
  'respuesta_promedio',
  'costo_total',
  'total_cosecha',
  'ticks_bloqueados',
  'colisiones',
  'restricciones',
  'combustible_usado',
  'combustible_comprado',
  'horas',
  'litros_diesel',
  'litros_por_ha',
  'litros_por_tonelada',
  'toneladas_perdidas',
  'metros_carro_rastrojo',
  'metros_carro_cultivo',
  'porcentaje_carro_rastrojo',
  'entradas_de_lado',
  'pasos_sobre_cultivo',
  'vueltas_instantaneas',
])

export function esMenorMejor(metrica: string): boolean {
  if (METRICAS_MENOR_ES_MEJOR.has(metrica)) return true
  if (metrica.startsWith('distancia_')) return true
  if (metrica.startsWith('costo_')) return true
  if (metrica.includes('ocioso')) return true
  return false
}

export const ETIQUETA_METRICA: Record<string, string> = {
  // Tiempo
  tiempo_completacion: 'Tiempo de completación',
  tiempo_completacion_h: 'Duración total (real)',
  tick_fin_cosecha: 'Tick fin de cosecha',
  tiempo_ocioso_cosechadora: 'Ocio promedio por cosechadora',
  tiempo_ocioso_total: 'Tiempo ocioso total',
  tiempo_ocioso_total_h: 'Tiempo ocioso total (real)',
  tiempo_transfiriendo: 'Tiempo transfiriendo (prom.)',
  porcentaje_ocioso: 'Porcentaje ocioso',
  espera_promedio_por_ciclo: 'Espera promedio por ciclo',
  num_ciclos: 'Ciclos de transferencia',
  horas: 'Duración',
  // Grano
  grano_cosechado_total: 'Grano cosechado total',
  grano_total_entregado: 'Grano entregado total',
  grano_entregado_total: 'Grano entregado total',
  grano_esperado_total: 'Grano esperado total',
  porcentaje_entregado: 'Porcentaje entregado',
  toneladas_entregadas: 'Toneladas entregadas',
  toneladas_perdidas: 'Toneladas perdidas',
  hectareas: 'Superficie cosechada',
  ha_por_hora: 'Rendimiento de flota (ha/h)',
  ha_por_hora_por_cosechadora: 'Rendimiento por cosechadora',
  // Coordinación
  servicios: 'Servicios solicitados',
  propuestas_por_servicio: 'Propuestas por servicio',
  restricciones: 'Restricciones registradas',
  respuesta_promedio: 'Tiempo de respuesta promedio',
  mensajes: 'Mensajes intercambiados',
  mensajes_enviados: 'Mensajes enviados',
  ticks_bloqueados: 'Ticks bloqueados',
  colisiones: 'Colisiones',
  utilizacion_carro: 'Utilización de carros',
  // Distancias y suelo
  distancia_total: 'Distancia total recorrida',
  distancia_recorrida: 'Distancia recorrida',
  distancia_cosechadora: 'Distancia prom. cosechadora',
  distancia_carro: 'Distancia prom. carro',
  distancia_cosechadora_carro_promedio: 'Distancia cosechadora–carro (prom.)',
  distancia_cosechadora_carro_minima: 'Distancia cosechadora–carro (mín.)',
  distancia_cosechadora_carro_maxima: 'Distancia cosechadora–carro (máx.)',
  metros_carro_camino: 'Carros sobre camino',
  metros_carro_rastrojo: 'Carros sobre rastrojo',
  metros_carro_cultivo: 'Carros sobre cultivo',
  porcentaje_carro_rastrojo: '% recorrido sobre rastrojo',
  // Combustible
  combustible_usado: 'Combustible usado',
  combustible_comprado: 'Combustible comprado',
  combustible_minimo: 'Nivel mínimo de combustible',
  recargas: 'Recargas de combustible',
  litros_diesel: 'Diésel consumido',
  litros_por_ha: 'Consumo por hectárea',
  litros_por_tonelada: 'Consumo por tonelada',
  // Hileras / movimiento
  eficiencia_campo: 'Eficiencia de campo',
  entradas_de_lado: 'Entradas de lado',
  pasos_sobre_cultivo: 'Pasos sobre cultivo',
  vueltas_instantaneas: 'Vueltas instantáneas',
  grano_en_marcha: 'Grano descargado en marcha',
  descargas_en_marcha: 'Descargas en marcha',
  ticks_en_marcha: 'Ticks descargando en marcha',
  // Despacho aprendido
  decisiones_despacho: 'Decisiones de despacho',
  pedidos_tabla: 'Pedidos por tabla aprendida',
  pedidos_respaldo: 'Pedidos por umbral respaldo',
  cliffs_despacho: 'Llenados forzados (cliffs)',
  // Costo J y economía
  costo_total: 'Costo total J',
  ganancia_cosecha: 'Ganancia neta de cosecha',
  utilidad_ciclo: 'Utilidad del ciclo',
  valor_cosecha: 'Valor de la cosecha',
  total_cosecha: 'Costo total de cosecha (MXN)',
  margen_cosecha: 'Margen de cosecha',
}

export function etiquetaMetrica(clave: string): string {
  if (ETIQUETA_METRICA[clave]) return ETIQUETA_METRICA[clave]
  if (clave.startsWith('costo_')) {
    const termino = clave.slice('costo_'.length).replace(/_/g, ' ')
    return `Costo J · ${termino}`
  }
  return clave
    .replace(/_/g, ' ')
    .replace(/^\w/, (c) => c.toUpperCase())
}

const CLAVES_FRACCION_PCT = new Set([
  'utilizacion_carro',
  'utilizacion',
  'margen_cosecha',
])

const CLAVES_PORCENTAJE = new Set([
  'eficiencia_campo',
  'porcentaje_ocioso',
  'porcentaje_entregado',
  'porcentaje_carro_rastrojo',
])

const CLAVES_TICKS = new Set([
  'tiempo_completacion',
  'tick_fin_cosecha',
  'tiempo_ocioso_cosechadora',
  'tiempo_ocioso_total',
  'tiempo_ocioso',
  'tiempo_transfiriendo',
  'espera_promedio_por_ciclo',
  'respuesta_promedio',
  'ticks_bloqueados',
  'ticks_en_marcha',
])

const CLAVES_TICKS_CON_REAL = new Set([
  'tiempo_completacion',
  'tick_fin_cosecha',
  'tiempo_ocioso_total',
  'tiempo_ocioso_cosechadora',
])

const CLAVES_GRANO = new Set([
  'grano_cosechado_total',
  'grano_total_entregado',
  'grano_entregado_total',
  'grano_esperado_total',
  'grano_en_marcha',
])

const CLAVES_MXN = new Set([
  'ganancia_cosecha',
  'utilidad_ciclo',
  'valor_cosecha',
  'total_cosecha',
  'costo_cosecha',
  'renta_cosechadoras',
  'renta_carros',
  'diesel',
  'perdidas_por_retraso',
  'produccion',
])

const CLAVES_DISTANCIA_CELDAS = new Set([
  'distancia_total',
  'distancia_recorrida',
  'distancia_cosechadora',
  'distancia_carro',
  'distancia_cosechadora_carro_promedio',
  'distancia_cosechadora_carro_minima',
  'distancia_cosechadora_carro_maxima',
])

export const DESCRIPCION_METRICA: Record<string, string> = {
  // Tiempo
  tiempo_completacion:
    'Duración total de la simulación hasta que todo el grano se entrega en bodega.',
  tiempo_completacion_h:
    'Duración total de la cosecha expresada en horas reales.',
  tick_fin_cosecha:
    'Tick en que se completa el corte de la última celda de cultivo.',
  tiempo_ocioso_cosechadora:
    'Promedio de ticks que cada cosechadora estuvo llena esperando un carro tolva.',
  tiempo_ocioso_total:
    'Suma de ticks ociosos de todas las cosechadoras esperando descarga.',
  tiempo_ocioso_total_h:
    'Tiempo ocioso acumulado de las cosechadoras en horas reales.',
  tiempo_transfiriendo:
    'Promedio de ticks que cada cosechadora dedicó a transferir grano.',
  porcentaje_ocioso:
    'Porcentaje del tiempo de cosecha en que las cosechadoras estuvieron esperando carro.',
  espera_promedio_por_ciclo:
    'Ticks promedio de espera de una cosechadora por cada ciclo de llenado.',
  num_ciclos:
    'Total de ciclos completos de llenado y descarga de las cosechadoras.',
  // Grano
  grano_cosechado_total:
    'Volumen total de grano cortado por las cosechadoras durante la corrida.',
  grano_total_entregado:
    'Volumen total de grano depositado exitosamente en la bodega.',
  grano_entregado_total:
    'Volumen total de grano depositado exitosamente en la bodega.',
  grano_esperado_total:
    'Grano total disponible en el campo al inicio de la simulación.',
  porcentaje_entregado:
    'Porcentaje del grano disponible en el campo que llegó a la bodega.',
  toneladas_entregadas:
    'Masa total de maíz entregada en bodega en toneladas métricas.',
  toneladas_perdidas:
    'Toneladas que se pierden en campo por cada día que tarda la cosecha (pérdida diaria de los precios).',
  hectareas:
    'Superficie agrícola efectiva del campo cosechado.',
  ha_por_hora:
    'Ritmo combinado de cosecha de toda la flota en hectáreas por hora.',
  ha_por_hora_por_cosechadora:
    'Ritmo medio de cosecha de cada cosechadora en hectáreas por hora.',
  // Coordinación
  servicios:
    'Número de solicitudes de descarga emitidas por las cosechadoras.',
  propuestas_por_servicio:
    'Promedio de ofertas recibidas de carros tolva por cada solicitud.',
  restricciones:
    'Eventos RESTRICCION: veces que una regla de operación impidió una acción (suma de todas las reglas).',
  respuesta_promedio:
    'Ticks promedio desde que una cosechadora pide servicio hasta que empieza a transferir.',
  mensajes:
    'Total de mensajes de coordinación intercambiados entre agentes.',
  mensajes_enviados:
    'Total de mensajes de coordinación enviados entre agentes.',
  ticks_bloqueados:
    'Eventos BLOQUEO: ticks en que un vehículo no pudo avanzar porque otro ocupaba su paso.',
  colisiones:
    'Ticks con dos vehículos en la misma celda o intercambiando posiciones (ideal: 0).',
  utilizacion_carro:
    'Fracción del tiempo que los carros tolva pasan fuera de base (promedio por carro).',
  // Distancias y suelo
  distancia_total:
    'Distancia acumulada recorrida por todos los vehículos de la flota.',
  distancia_recorrida:
    'Distancia acumulada recorrida durante la simulación.',
  distancia_cosechadora:
    'Distancia promedio recorrida por cada cosechadora.',
  distancia_carro:
    'Distancia promedio recorrida por cada carro tolva.',
  distancia_cosechadora_carro_promedio:
    'Distancia Manhattan promedio, tick a tick, de cada cosechadora al carro más cercano.',
  distancia_cosechadora_carro_minima:
    'Distancia Manhattan mínima de una cosechadora al carro más cercano en toda la corrida.',
  distancia_cosechadora_carro_maxima:
    'Distancia Manhattan máxima de una cosechadora al carro más cercano en toda la corrida.',
  metros_carro_camino:
    'Metros recorridos por los carros tolva sobre caminos o cabeceras habilitadas.',
  metros_carro_rastrojo:
    'Metros recorridos por los carros sobre terreno ya cosechado (compactación).',
  metros_carro_cultivo:
    'Metros recorridos por los carros pisando cultivo en pie (ideal: 0 m).',
  porcentaje_carro_rastrojo:
    'Proporción del recorrido de los carros hecha sobre rastrojo fuera de caminos.',
  // Combustible
  combustible_usado:
    'Consumo acumulado de diésel de toda la flota durante la cosecha.',
  combustible_comprado:
    'Litros de diésel recargados durante la jornada.',
  combustible_minimo:
    'Nivel más bajo de combustible alcanzado por cualquier vehículo.',
  recargas:
    'Número de veces que un vehículo recargó combustible.',
  litros_diesel:
    'Total de litros de diésel consumidos en la evaluación económica.',
  litros_por_ha:
    'Consumo promedio de diésel por cada hectárea cosechada.',
  litros_por_tonelada:
    'Consumo promedio de diésel por cada tonelada de maíz entregada.',
  // Hileras / movimiento
  eficiencia_campo:
    'Porcentaje del tiempo activo de cosechadoras dedicado a cortar cultivo.',
  entradas_de_lado:
    'Veces que una cosechadora cortó una hilera de lado fuera de cabecera (ideal: 0).',
  pasos_sobre_cultivo:
    'Pasos de cosechadora sobre cultivo en pie sin cosechar (ideal: 0).',
  vueltas_instantaneas:
    'Giros de 180° sin curva ni maniobra de cabecera (ideal: 0).',
  grano_en_marcha:
    'Volumen de grano transferido mientras la cosechadora seguía avanzando.',
  descargas_en_marcha:
    'Número de transferencias realizadas en movimiento (on-the-go).',
  ticks_en_marcha:
    'Ticks totales durante los cuales ocurrió transferencia en marcha.',
  // Despacho aprendido
  decisiones_despacho:
    'Total de decisiones tomadas por la política de despacho aprendido.',
  pedidos_tabla:
    'Solicitudes decididas consultando directamente la tabla Q/SARSA.',
  pedidos_respaldo:
    'Solicitudes resueltas con el umbral de respaldo por estado desconocido.',
  cliffs_despacho:
    'Llenados forzados en que la cosechadora llegó al 100 % antes de pedir carro.',
  // Costo J
  costo_total:
    'Valor de la función objetivo compuesta J (menor indica mejor desempeño global).',
}

export function descripcionMetrica(clave: string): string {
  if (DESCRIPCION_METRICA[clave]) return DESCRIPCION_METRICA[clave]
  if (clave.startsWith('costo_')) {
    const termino = clave.slice('costo_'.length).replace(/_/g, ' ')
    return `Contribución ponderada del término "${termino}" al costo compuesto J.`
  }
  return `Indicador "${etiquetaMetrica(clave)}" calculado al finalizar la corrida.`
}

/** Obtiene la duración real en horas a partir de ticks y segundos_por_tick o de campos reales/economía. */
export function horasRealesCorrida(corrida: {
  metricas: Record<string, number>
  reales?: Record<string, number> | null
  economia?: { horas?: number } | null
  mundo?: { segundos_por_tick?: number | null } | null
}): number | null {
  const dt = corrida.mundo?.segundos_por_tick
  const ticks = corrida.metricas?.tiempo_completacion
  if (dt != null && dt > 0 && typeof ticks === 'number' && Number.isFinite(ticks)) {
    return (ticks * dt) / 3600
  }
  const realH =
    corrida.reales?.tiempo_completacion_h ??
    corrida.reales?.horas ??
    corrida.economia?.horas
  return typeof realH === 'number' && Number.isFinite(realH) ? realH : null
}

export interface OpcionesFormatoMetrica {
  segundosPorTick?: number | null
  compacto?: boolean
}

export function formatoValorMetrica(
  clave: string,
  valor: number | null | undefined,
  opciones: OpcionesFormatoMetrica = {},
): string {
  if (valor == null || !Number.isFinite(valor)) return '—'
  const dt = opciones.segundosPorTick ?? null
  const esReal = dt != null && dt > 0

  if (CLAVES_FRACCION_PCT.has(clave)) {
    return formatoFraccionPorcentaje(valor, 1)
  }
  if (clave.startsWith('porcentaje_') || CLAVES_PORCENTAJE.has(clave)) {
    return formatoPorcentaje(valor, 1)
  }
  if (CLAVES_MXN.has(clave)) {
    return formatoMXN(valor)
  }
  if (
    clave === 'horas' ||
    clave === 'horas_medias' ||
    clave === 'tiempo_completacion_h' ||
    clave === 'tiempo_ocioso_total_h'
  ) {
    return formatoHoras(valor)
  }
  if (CLAVES_TICKS.has(clave)) {
    if (CLAVES_TICKS_CON_REAL.has(clave) && esReal && !opciones.compacto) {
      return formatoTicks(valor, dt)
    }
    return formatoTicks(valor)
  }
  if (CLAVES_GRANO.has(clave)) {
    return formatoGrano(valor, esReal, opciones.compacto)
  }
  if (clave === 'toneladas_entregadas' || clave === 'toneladas_perdidas') {
    return formatoToneladas(valor)
  }
  if (clave === 'hectareas') {
    return formatoHectareas(valor)
  }
  if (clave === 'ha_por_hora' || clave === 'ha_por_hora_por_cosechadora') {
    return `${formatoDecimal(valor, 2)} ha/h`
  }
  if (clave === 'litros_por_ha') {
    return `${formatoDecimal(valor, 2)} L/ha`
  }
  if (clave === 'litros_por_tonelada') {
    return `${formatoDecimal(valor, 2)} L/t`
  }
  if (
    clave === 'combustible_usado' ||
    clave === 'combustible_comprado' ||
    clave === 'combustible_minimo' ||
    clave === 'litros_diesel'
  ) {
    // litros solo en G real (2.5); en A–F el combustible está en unidades del modelo
    return esReal || clave === 'litros_diesel'
      ? `${formatoDecimal(valor, 1)} L`
      : `${formatoDecimal(valor, 1)} u.`
  }
  if (clave.startsWith('metros_')) {
    return `${formatoEntero(Math.round(valor))} m`
  }
  if (CLAVES_DISTANCIA_CELDAS.has(clave)) {
    const num = Number.isInteger(valor)
      ? formatoEntero(valor)
      : formatoDecimal(valor, 1)
    return `${num} ${valor === 1 ? 'celda' : 'celdas'}`
  }
  if (clave === 'propuestas_por_servicio') {
    return formatoDecimal(valor, 2)
  }
  if (Number.isInteger(valor)) return formatoEntero(valor)
  return formatoDecimal(valor, 1)
}
