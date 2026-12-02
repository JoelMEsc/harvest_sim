import type {
  Actividad,
  AgenteResumen,
  Corrida,
  Economia,
  EstadoGlobal,
  Estrategia,
  Experimento,
  MapaCalor,
  RecomendacionGuardada,
  Replay,
  SerieTemporal,
} from '@/types/datos'

function generarSerie(
  ticksTotales: number,
  ocioFinal: number,
  granoTotal: number,
  bloqueosFinal: number,
  distMedia: number,
): SerieTemporal {
  const n = 120
  const tick: number[] = []
  const ocioso_acumulado: number[] = []
  const cosechado_acumulado: number[] = []
  const entregado_en_bodega: number[] = []
  const en_transito: number[] = []
  const distancia_cosechadora_carro: (number | null)[] = []
  const bloqueos_acumulados: number[] = []

  const agentesIds = ['C1', 'C2', 'T1', 'T2']
  const por_agente: SerieTemporal['por_agente'] = {}
  for (const id of agentesIds) {
    por_agente[id] = { carga: [], combustible: [], ocioso_acumulado: [] }
  }

  for (let i = 0; i < n; i++) {
    const p = i / (n - 1)
    const t = Math.round(p * ticksTotales)
    tick.push(t)

    const cos = Math.round(granoTotal * Math.min(1, p * 1.03))
    const ent = Math.round(granoTotal * Math.max(0, (p - 0.04) / 0.96))
    const trans = Math.max(0, cos - ent)
    cosechado_acumulado.push(cos)
    entregado_en_bodega.push(ent)
    en_transito.push(trans)

    const ocio = Math.round(ocioFinal * Math.pow(p, 1.12))
    ocioso_acumulado.push(ocio)

    const dist =
      p > 0.98
        ? null
        : Number(
            (distMedia + Math.sin(i * 0.45) * 4.2 + Math.cos(i * 0.2) * 2.1).toFixed(1),
          )
    distancia_cosechadora_carro.push(dist)

    bloqueos_acumulados.push(Math.round(bloqueosFinal * Math.pow(p, 1.25)))

    // Agentes sintéticos coherentes
    const cicloC1 = ((i * 11) % 100) / 100
    const cicloC2 = (((i + 5) * 11) % 100) / 100
    const cicloT1 = ((i * 7) % 100) / 100
    const cicloT2 = (((i + 8) * 7) % 100) / 100

    por_agente.C1.carga.push(Math.round(cicloC1 * 120))
    por_agente.C1.combustible.push(Number((420 - p * 142).toFixed(1)))
    por_agente.C1.ocioso_acumulado.push(Math.round(ocio * 0.48))

    por_agente.C2.carga.push(Math.round(cicloC2 * 120))
    por_agente.C2.combustible.push(Number((420 - p * 138).toFixed(1)))
    por_agente.C2.ocioso_acumulado.push(Math.round(ocio * 0.52))

    por_agente.T1.carga.push(Math.round(cicloT1 * 240))
    por_agente.T1.combustible.push(Number((260 - p * 74).toFixed(1)))
    por_agente.T1.ocioso_acumulado.push(Math.round(ocio * 0.22))

    por_agente.T2.carga.push(Math.round(cicloT2 * 240))
    por_agente.T2.combustible.push(Number((260 - p * 71).toFixed(1)))
    por_agente.T2.ocioso_acumulado.push(Math.round(ocio * 0.25))
  }

  return {
    tick,
    ocioso_acumulado,
    cosechado_acumulado,
    entregado_en_bodega,
    en_transito,
    distancia_cosechadora_carro,
    bloqueos_acumulados,
    por_agente,
  }
}

function generarMapaCalor(ancho: number, alto: number, semilla: number, esEspera: boolean): MapaCalor {
  const datos = new Array<number>(ancho * alto).fill(0)
  for (let y = 0; y < alto; y++) {
    for (let x = 0; x < ancho; x++) {
      let v: number
      if (esEspera) {
        // Puntos calientes cerca de cabeceras y bordes de surco
        const d1 = Math.hypot(x - 18, y - 24)
        const d2 = Math.hypot(x - 52, y - 30)
        const d3 = Math.hypot(x - 10, y - 10)
        v = Math.max(0, 18 - d1 * 1.4) + Math.max(0, 15 - d2 * 1.3) + Math.max(0, 12 - d3 * 1.1)
      } else {
        // Tráfico concentrado en caminos perimetrales y acceso a bodega (x=4, y=26)
        const enCamino = x === 4 || x === 38 || y === 4 || y === alto - 5
        const cercaBodega = Math.hypot(x - 4, y - 26)
        v = (enCamino ? 16 : 3) + Math.max(0, 28 - cercaBodega * 2.2)
      }
      const ruido = ((x * 31 + y * 17 + semilla * 13) % 7) * 0.6
      datos[y * ancho + x] = Number(Math.max(0, v + ruido).toFixed(1))
    }
  }
  return { ancho, alto, datos }
}

function generarAgentes(ticksTotales: number, factorOcio: number): AgenteResumen[] {
  const bloque = Math.floor(ticksTotales / 12)
  const tramosC = (offset: number) => {
    const res = []
    let cursor = 0
    for (let i = 0; i < 12 && cursor < ticksTotales; i++) {
      const fin = i === 11 ? ticksTotales : Math.min(ticksTotales, cursor + bloque)
      const mod = (i + offset) % 4
      const estado =
        mod === 0
          ? 'COSECHANDO'
          : mod === 1
            ? 'DESCARGANDO'
            : mod === 2
              ? factorOcio > 0.14
                ? 'ESPERANDO_CARRO'
                : 'COSECHANDO'
              : 'MOVIENDOSE'
      res.push({ inicio: cursor, fin, estado })
      cursor = fin
    }
    return res
  }

  const tramosT = (offset: number) => {
    const res = []
    let cursor = 0
    for (let i = 0; i < 12 && cursor < ticksTotales; i++) {
      const fin = i === 11 ? ticksTotales : Math.min(ticksTotales, cursor + bloque)
      const mod = (i + offset) % 4
      const estado =
        mod === 0
          ? 'YENDO_A_COSECHADORA'
          : mod === 1
            ? 'RECIBIENDO_GRANO'
            : mod === 2
              ? 'YENDO_A_BODEGA'
              : 'DEPOSITANDO'
      res.push({ inicio: cursor, fin, estado })
      cursor = fin
    }
    return res
  }

  const ocioTicks = Math.round(ticksTotales * factorOcio)
  const cosechaTicks = Math.round(ticksTotales * (0.64 - factorOcio * 0.4))
  const descargaTicks = Math.round(ticksTotales * 0.16)
  const movTicks = Math.max(0, ticksTotales - ocioTicks - cosechaTicks - descargaTicks)

  return [
    {
      id: 'C1',
      tipo: 'COSECHADORA',
      capacidad: 120,
      ticks_por_estado: {
        COSECHANDO: cosechaTicks,
        DESCARGANDO: descargaTicks,
        ESPERANDO_CARRO: ocioTicks,
        MOVIENDOSE: movTicks,
      },
      tramos: tramosC(0),
      metricas: {
        celdas_cosechadas: 1248,
        tiempo_ocioso: ocioTicks,
        distancia_recorrida: 1842,
        combustible_usado: 142.3,
      },
    },
    {
      id: 'C2',
      tipo: 'COSECHADORA',
      capacidad: 120,
      ticks_por_estado: {
        COSECHANDO: cosechaTicks - 45,
        DESCARGANDO: descargaTicks + 15,
        ESPERANDO_CARRO: ocioTicks + 30,
        MOVIENDOSE: movTicks,
      },
      tramos: tramosC(2),
      metricas: {
        celdas_cosechadas: 1212,
        tiempo_ocioso: ocioTicks + 30,
        distancia_recorrida: 1796,
        combustible_usado: 138.1,
      },
    },
    {
      id: 'T1',
      tipo: 'CARRO',
      capacidad: 240,
      ticks_por_estado: {
        YENDO_A_COSECHADORA: Math.round(ticksTotales * 0.28),
        RECIBIENDO_GRANO: descargaTicks,
        YENDO_A_BODEGA: Math.round(ticksTotales * 0.26),
        DEPOSITANDO: Math.round(ticksTotales * 0.14),
        EN_ESPERA: Math.round(ticksTotales * 0.16),
      },
      tramos: tramosT(0),
      metricas: {
        viajes_bodega: 24,
        grano_entregado: 4860,
        distancia_recorrida: 3120,
        utilizacion: Number((84 - factorOcio * 90).toFixed(1)),
      },
    },
    {
      id: 'T2',
      tipo: 'CARRO',
      capacidad: 240,
      ticks_por_estado: {
        YENDO_A_COSECHADORA: Math.round(ticksTotales * 0.27),
        RECIBIENDO_GRANO: descargaTicks,
        YENDO_A_BODEGA: Math.round(ticksTotales * 0.25),
        DEPOSITANDO: Math.round(ticksTotales * 0.14),
        EN_ESPERA: Math.round(ticksTotales * 0.18),
      },
      tramos: tramosT(1),
      metricas: {
        viajes_bodega: 23,
        grano_entregado: 4680,
        distancia_recorrida: 2990,
        utilizacion: Number((82 - factorOcio * 85).toFixed(1)),
      },
    },
  ]
}

function generarEconomia(
  horas: number,
  toneladas: number,
  litros: number,
  ocioC1: number,
  ocioC2: number,
): Economia {
  const rentaCosechadoras = Math.round(horas * 2 * 3600)
  const rentaCarros = Math.round(horas * 2 * 1450)
  const diesel = Math.round(litros * 25.4)
  const perdidas = Math.round(Math.max(0, horas - 2.4) * 2800)
  const totalCosecha = rentaCosechadoras + rentaCarros + diesel + perdidas
  const produccion = 148000
  const valorCosecha = Math.round(toneladas * 5950)
  const gananciaCosecha = valorCosecha - totalCosecha
  const utilidadCiclo = gananciaCosecha - produccion

  return {
    modo_cobro: 'hora',
    flota: { cosechadoras: 2, carros: 2 },
    hectareas: 10.6,
    horas,
    dias: Number((horas / 10).toFixed(2)),
    ha_por_dia: Number(((10.6 / horas) * 10).toFixed(1)),
    toneladas_entregadas: toneladas,
    toneladas_por_dia: [toneladas],
    toneladas_perdidas: Number(Math.max(0.2, (horas - 2.3) * 0.9).toFixed(2)),
    litros_diesel: litros,
    litros_por_ha: Number((litros / 10.6).toFixed(2)),
    costos: {
      renta_cosechadoras: rentaCosechadoras,
      renta_carros: rentaCarros,
      diesel,
      perdidas_por_retraso: perdidas,
      total_cosecha: totalCosecha,
      produccion,
    },
    valor_cosecha: valorCosecha,
    ganancia_cosecha: gananciaCosecha,
    utilidad_ciclo: utilidadCiclo,
    margen_cosecha: Number((gananciaCosecha / valorCosecha).toFixed(4)),
    punto_de_equilibrio_t_ha: Number((totalCosecha / (10.6 * 5950)).toFixed(2)),
    ocio_h: { C1: ocioC1, C2: ocioC2 },
  }
}

function crearCorridaMuestra(opts: {
  id: string
  estrategia: Estrategia
  seed: number
  creado: string
  ticks: number
  porcentajeOcioso: number
  toneladas: number
  litros: number
  bloqueos: number
  distMedia: number
}): Corrida {
  const horas = Number(((opts.ticks * 1.44) / 3600).toFixed(2))
  const ocioTotal = Math.round(opts.ticks * (opts.porcentajeOcioso / 100) * 2)
  const granoTotal = Math.round(opts.toneladas * 1000)
  const ocioH = Number((((ocioTotal / 2) * 1.44) / 3600).toFixed(2))

  return {
    id: opts.id,
    escenario: 'escenario_g_real',
    titulo: `Escenario G real — ${opts.estrategia}`,
    grupo: 'principal',
    estrategia: opts.estrategia,
    seed: opts.seed,
    schema_version: '2.0',
    origen: 'publicador',
    creado: opts.creado,
    mundo: {
      ancho: 76,
      alto: 52,
      tamano_celda_m: 12,
      hectareas: 10.6,
      num_cosechadoras: 2,
      num_carros: 2,
      segundos_por_tick: 1.44,
    },
    metricas: {
      tiempo_completacion: opts.ticks,
      porcentaje_ocioso: opts.porcentajeOcioso,
      tiempo_ocioso_total: ocioTotal,
      grano_cosechado_total: Math.round(granoTotal * 1.006),
      grano_total_entregado: granoTotal,
      porcentaje_entregado: 99.4,
      utilizacion_carro: Number(((86 - opts.porcentajeOcioso * 0.9) / 100).toFixed(3)),
      eficiencia_campo: Number((74 - opts.porcentajeOcioso * 0.45).toFixed(1)),
      ticks_bloqueados: opts.bloqueos,
      colisiones: 0,
      combustible_usado: opts.litros,
      distancia_total: 9748 + opts.bloqueos * 12,
    },
    reales: {
      tiempo_completacion_h: horas,
      tiempo_ocioso_total_h: Number(((ocioTotal * 1.44) / 3600).toFixed(3)),
      toneladas_entregadas: opts.toneladas,
      hectareas: 10.6,
      ha_por_hora: Number((10.6 / horas).toFixed(2)),
      litros_por_ha: Number((opts.litros / 10.6).toFixed(2)),
      litros_por_tonelada: Number((opts.litros / opts.toneladas).toFixed(2)),
    },
    economia: generarEconomia(horas, opts.toneladas, opts.litros, ocioH, ocioH + 0.04),
    agentes: generarAgentes(opts.ticks, opts.porcentajeOcioso / 100),
    series: generarSerie(opts.ticks, ocioTotal, granoTotal, opts.bloqueos, opts.distMedia),
    mapas: {
      espera: generarMapaCalor(76, 52, opts.seed + 1, true),
      trafico: generarMapaCalor(76, 52, opts.seed + 2, false),
    },
    replay_trozos: 1,
  }
}

export const CORRIDAS_MUESTRA: Corrida[] = [
  crearCorridaMuestra({
    id: 'escenario_g_real__anticipada_plus__s0',
    estrategia: 'anticipada_plus',
    seed: 0,
    creado: '2026-12-01T18:40:00Z',
    ticks: 6320,
    porcentajeOcioso: 7.4,
    toneladas: 95.8,
    litros: 408.5,
    bloqueos: 11,
    distMedia: 12.4,
  }),
  crearCorridaMuestra({
    id: 'escenario_g_real__subasta__s0',
    estrategia: 'subasta',
    seed: 0,
    creado: '2026-12-01T18:22:00Z',
    ticks: 6690,
    porcentajeOcioso: 13.8,
    toneladas: 95.1,
    litros: 429.2,
    bloqueos: 24,
    distMedia: 16.9,
  }),
  crearCorridaMuestra({
    id: 'escenario_g_real__base__s0',
    estrategia: 'base',
    seed: 0,
    creado: '2026-12-01T18:05:00Z',
    ticks: 7340,
    porcentajeOcioso: 23.6,
    toneladas: 94.3,
    litros: 458.0,
    bloqueos: 49,
    distMedia: 24.2,
  }),
]

export const EXPERIMENTOS_MUESTRA: Experimento[] = [
  {
    nombre: 'comparativa_estrategias_g_real',
    descripcion:
      'Evaluación pareada de 6 estrategias de coordinación sobre el escenario G real (76×52 celdas de 12 m, 2 cosechadoras + 2 carros tolva, 10 semillas) y barrido de umbral de llamada anticipada.',
    metrica: 'tiempo_completacion',
    escenarios: ['escenario_g_real'],
    estrategias: [
      'base',
      'subasta',
      'anticipada',
      'anticipada_plus',
      'qlearning',
      'sarsa',
    ],
    referencia: 'base',
    barrido: {
      umbral_llamada: [0.55, 0.65, 0.75, 0.85, 0.95],
    },
    resumen: [
      {
        escenario: 'escenario_g_real',
        estrategia: 'base',
        umbral_llamada: 0.95,
        tiempo_completacion_media: 7345,
        tiempo_completacion_desv: 142,
        tiempo_completacion_ic95: 88,
        porcentaje_ocioso_media: 23.4,
      },
      {
        escenario: 'escenario_g_real',
        estrategia: 'subasta',
        umbral_llamada: 0.85,
        tiempo_completacion_media: 6710,
        tiempo_completacion_desv: 118,
        tiempo_completacion_ic95: 73,
        porcentaje_ocioso_media: 14.1,
      },
      {
        escenario: 'escenario_g_real',
        estrategia: 'anticipada',
        umbral_llamada: 0.75,
        tiempo_completacion_media: 6490,
        tiempo_completacion_desv: 96,
        tiempo_completacion_ic95: 59,
        porcentaje_ocioso_media: 9.8,
      },
      {
        escenario: 'escenario_g_real',
        estrategia: 'anticipada_plus',
        umbral_llamada: 0.65,
        tiempo_completacion_media: 6328,
        tiempo_completacion_desv: 84,
        tiempo_completacion_ic95: 52,
        porcentaje_ocioso_media: 7.5,
      },
      {
        escenario: 'escenario_g_real',
        estrategia: 'qlearning',
        umbral_llamada: 0.55,
        tiempo_completacion_media: 6585,
        tiempo_completacion_desv: 165,
        tiempo_completacion_ic95: 102,
        porcentaje_ocioso_media: 11.4,
      },
      {
        escenario: 'escenario_g_real',
        estrategia: 'sarsa',
        umbral_llamada: 0.75,
        tiempo_completacion_media: 6640,
        tiempo_completacion_desv: 151,
        tiempo_completacion_ic95: 94,
        porcentaje_ocioso_media: 12.6,
      },
    ],
    comparacion: [
      {
        metrica: 'tiempo_completacion',
        estrategia: 'anticipada_plus',
        diferencia_media: -1017,
        ic95: 68,
        veredicto: 'mejora',
      },
      {
        metrica: 'tiempo_completacion',
        estrategia: 'anticipada',
        diferencia_media: -855,
        ic95: 74,
        veredicto: 'mejora',
      },
      {
        metrica: 'tiempo_completacion',
        estrategia: 'qlearning',
        diferencia_media: -760,
        ic95: 115,
        veredicto: 'mejora',
      },
      {
        metrica: 'tiempo_completacion',
        estrategia: 'sarsa',
        diferencia_media: -705,
        ic95: 109,
        veredicto: 'mejora',
      },
      {
        metrica: 'tiempo_completacion',
        estrategia: 'subasta',
        diferencia_media: -635,
        ic95: 91,
        veredicto: 'mejora',
      },
    ],
    filas: 60,
    creado: '2026-12-01T19:10:00Z',
  },
]

export const ACTIVIDAD_MUESTRA: Actividad[] = [
  {
    id: 'act-1',
    tipo: 'publicacion',
    origen: 'publicador',
    mensaje: 'Se publicaron 3 corridas del escenario G real y el estudio comparativo.',
    datos: { corridas: 3, experimentos: 1 },
    creado: '2026-12-01T19:12:00Z',
    enlace: '/corridas/escenario_g_real__anticipada_plus__s0',
  },
  {
    id: 'act-2',
    tipo: 'bot_comando',
    origen: 'bot',
    mensaje: 'Bot Telegram ejecutó /correr escenario_g_real anticipada_plus 0',
    datos: { comando: '/correr', usuario: '@oswaldo' },
    creado: '2026-12-01T18:45:00Z',
    enlace: '/corridas/escenario_g_real__anticipada_plus__s0',
  },
  {
    id: 'act-3',
    tipo: 'recomendacion',
    origen: 'bot',
    mensaje: 'Bot Telegram recomendó flota 2 cosechadoras + 2 carros para campo 912×624 m.',
    datos: { cosechadoras: 2, carros: 2 },
    creado: '2026-12-01T18:10:00Z',
    enlace: '/simulador',
  },
  {
    id: 'act-4',
    tipo: 'sesion',
    origen: 'servidor',
    mensaje: 'Sesión en vivo finalizada en escenario_g_real (estrategia subasta).',
    datos: { ticks: 6690 },
    creado: '2026-12-01T17:30:00Z',
    enlace: '/corridas/escenario_g_real__subasta__s0',
  },
]

export const ESTADO_GLOBAL_MUESTRA: EstadoGlobal = {
  actualizado: '2026-12-01T19:12:00Z',
  num_corridas: CORRIDAS_MUESTRA.length,
  num_experimentos: EXPERIMENTOS_MUESTRA.length,
  version: '2.0-muestra',
}

export const RECOMENDACIONES_MUESTRA: RecomendacionGuardada[] = [
  {
    id: 'rec-muestra-1',
    campo: { largo_m: 912, ancho_m: 624, hectareas: 56.9 },
    recomendada: { cosechadoras: 2, carros: 2 },
    mayor_ganancia: 528400,
    empate: false,
    flotas: [
      {
        flota: { cosechadoras: 1, carros: 1 },
        ganancia_media: 472100,
        ganancia_ic95: 9800,
        costo_cosecha_medio: 61400,
        dias_medios: 1.8,
        horas_medias: 18.2,
      },
      {
        flota: { cosechadoras: 2, carros: 2 },
        ganancia_media: 528400,
        ganancia_ic95: 6400,
        costo_cosecha_medio: 43200,
        dias_medios: 0.9,
        horas_medias: 9.1,
        significativa: true,
      },
      {
        flota: { cosechadoras: 3, carros: 3 },
        ganancia_media: 509200,
        ganancia_ic95: 7900,
        costo_cosecha_medio: 54900,
        dias_medios: 0.65,
        horas_medias: 6.5,
      },
    ],
    sensibilidad: [
      {
        precio: 'diesel',
        factor: 0.8,
        valor: 20.3,
        recomendada: { cosechadoras: 2, carros: 2 },
        cambia: false,
      },
      {
        precio: 'diesel',
        factor: 1.2,
        valor: 30.5,
        recomendada: { cosechadoras: 2, carros: 2 },
        cambia: false,
      },
    ],
    creado: '2026-12-01T18:10:00Z',
  },
]

export function generarReplayMuestra(corridaId: string): Replay {
  const ancho = 76
  const alto = 52
  const bodega: [number, number] = [3, 26]
  const caminos: [number, number][] = []
  const obstaculos: [number, number][] = []
  const fuera_de_campo: [number, number][] = []

  for (let x = 0; x < ancho; x++) {
    caminos.push([x, 3], [x, alto - 4])
  }
  for (let y = 3; y <= alto - 4; y++) {
    caminos.push([4, y], [38, y])
  }
  for (let x = 22; x <= 25; x++) {
    for (let y = 18; y <= 21; y++) {
      obstaculos.push([x, y])
    }
  }
  for (let x = 0; x < 4; x++) {
    for (let y = 0; y < 8; y++) {
      fuera_de_campo.push([x, y])
    }
  }

  const estados = [
    'COSECHANDO',
    'DESCARGANDO',
    'ESPERANDO_CARRO',
    'MOVIENDOSE',
    'YENDO_A_COSECHADORA',
    'RECIBIENDO_GRANO',
    'YENDO_A_BODEGA',
    'DEPOSITANDO',
  ]

  const cuadros: Replay['cuadros'] = []
  const totalCuadros = 160
  const seedShift = corridaId.includes('base') ? 4 : corridaId.includes('subasta') ? 2 : 0

  for (let f = 0; f < totalCuadros; f++) {
    const t = f * 40
    const fila1 = 6 + Math.floor(f / 9)
    const col1 = 8 + ((f * 3) % 28)
    const fila2 = 28 + Math.floor(f / 9)
    const col2 = 42 + ((f * 3) % 28)

    const t1x = f % 20 < 10 ? Math.max(4, Math.round(col1 - (f % 10) * 2)) : 4 + ((f % 10) * 2)
    const t1y = Math.min(alto - 6, Math.max(5, fila1))
    const t2x = f % 22 < 11 ? Math.max(4, Math.round(col2 - (f % 11) * 3)) : 4 + ((f % 11) * 3)
    const t2y = Math.min(alto - 6, Math.max(5, fila2))

    const c: [number, number][] = []
    for (let dx = 0; dx < 3; dx++) {
      const cx1 = Math.min(36, col1 + dx)
      const cx2 = Math.min(ancho - 4, col2 + dx)
      if (fila1 < 25) c.push([cx1, fila1])
      if (fila2 < alto - 5) c.push([cx2, fila2])
    }

    const estC1 = (f + seedShift) % 15 === 0 ? 2 : (f % 9 === 0 ? 1 : 0)
    const estC2 = (f + seedShift + 3) % 15 === 0 ? 2 : (f % 10 === 0 ? 1 : 0)
    const estT1 = f % 20 < 8 ? 4 : f % 20 < 12 ? 5 : f % 20 < 18 ? 6 : 7
    const estT2 = f % 22 < 9 ? 4 : f % 22 < 13 ? 5 : f % 22 < 19 ? 6 : 7

    cuadros.push({
      t,
      a: [
        [col1, Math.min(24, fila1), estC1, (f * 13) % 120],
        [col2, Math.min(alto - 6, fila2), estC2, ((f + 4) * 13) % 120],
        [t1x, t1y, estT1, (f * 19) % 240],
        [t2x, t2y, estT2, ((f + 7) * 19) % 240],
      ],
      c,
    })
  }

  return {
    mundo: {
      ancho,
      alto,
      bodega,
      bases: { C1: [6, 6], C2: [40, 28], T1: [4, 24], T2: [4, 28] },
      obstaculos,
      fuera_de_campo,
      caminos,
    },
    agentes: [
      { id: 'C1', tipo: 'COSECHADORA', capacidad: 120 },
      { id: 'C2', tipo: 'COSECHADORA', capacidad: 120 },
      { id: 'T1', tipo: 'CARRO', capacidad: 240 },
      { id: 'T2', tipo: 'CARRO', capacidad: 240 },
    ],
    estados,
    paso: 40,
    cuadros,
  }
}
