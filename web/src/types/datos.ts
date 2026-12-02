export type Estrategia =
  | 'base'
  | 'subasta'
  | 'anticipada'
  | 'anticipada_plus'
  | 'qlearning'
  | 'sarsa'

export interface SerieTemporal {
  // series reducidas (≤ 600 puntos)
  tick: number[]
  ocioso_acumulado: number[]
  cosechado_acumulado: number[]
  entregado_en_bodega: number[]
  en_transito: number[]
  distancia_cosechadora_carro: (number | null)[]
  bloqueos_acumulados: number[]
  por_agente: Record<
    string,
    {
      carga: number[]
      combustible: (number | null)[]
      ocioso_acumulado: number[]
    }
  >
}

export interface MapaCalor {
  ancho: number
  alto: number
  datos: number[]
} // fila por fila, y=0 primero

export interface TramoEstado {
  inicio: number
  fin: number
  estado: string
} // ticks [inicio, fin)

export interface AgenteResumen {
  id: string
  tipo: 'COSECHADORA' | 'CARRO'
  capacidad: number
  ticks_por_estado: Record<string, number>
  tramos: TramoEstado[] // para el Gantt
  metricas: Record<string, number> // escalares de metricas.por_agente
}

export interface Economia {
  modo_cobro: 'hora' | 'dia' | 'ha'
  flota: { cosechadoras: number; carros: number }
  hectareas: number
  horas: number
  dias: number
  ha_por_dia: number
  toneladas_entregadas: number
  toneladas_por_dia: number[]
  toneladas_perdidas: number
  litros_diesel: number
  litros_por_ha: number
  costos: {
    renta_cosechadoras: number
    renta_carros: number
    diesel: number
    perdidas_por_retraso: number
    total_cosecha: number
    produccion: number
  }
  valor_cosecha: number
  ganancia_cosecha: number
  utilidad_ciclo: number
  margen_cosecha: number
  punto_de_equilibrio_t_ha: number
  ocio_h: Record<string, number>
  [k: string]: unknown
}

export interface Corrida {
  id: string // p.ej. "escenario_g_real__anticipada_plus__s0" o "sim-20261202-0315"
  escenario: string
  titulo: string
  grupo: 'principal' | 'estudio' | 'prueba' | 'campo' | 'sesion'
  estrategia: Estrategia
  seed: number
  schema_version: string
  origen: 'publicador' | 'servidor' | 'dashboard' | 'bot' | 'sesion'
  creado: string // ISO 8601
  mundo: {
    ancho: number
    alto: number
    tamano_celda_m: number | null
    hectareas: number | null
    num_cosechadoras: number
    num_carros: number
    segundos_por_tick: number | null
  }
  metricas: Record<string, number> // escalares de calcular_metricas (tiempo_completacion, porcentaje_ocioso, ...)
  reales: Record<string, number> | null // unidades reales (horas, toneladas, ha/h, L/ha...) si el escenario es G real
  economia: Economia | null
  agentes: AgenteResumen[]
  series: SerieTemporal
  mapas: { espera: MapaCalor; trafico: MapaCalor }
  replay_trozos: number // cuántos docs hay en la subcolección replay
}

// corridas/{id}/replay/{i}  (i = "000", "001", ...) — cada doc: { i: number, datos: string } ; concatenar `datos` en orden y JSON.parse → Replay
export interface Replay {
  mundo: {
    ancho: number
    alto: number
    bodega: [number, number]
    bases: Record<string, [number, number]>
    obstaculos: [number, number][]
    fuera_de_campo: [number, number][]
    caminos: [number, number][]
  }
  agentes: {
    id: string
    tipo: 'COSECHADORA' | 'CARRO'
    capacidad: number
  }[]
  estados: string[] // catálogo: índice → nombre de estado
  paso: number // cada cuántos ticks hay un cuadro
  cuadros: {
    t: number // tick
    a: [number, number, number, number][] // por agente, en el orden de `agentes`: [x, y, idx_estado, carga]
    c: [number, number][] // celdas cosechadas desde el cuadro anterior
  }[]
}

export type VeredictoExperimento =
  | 'mejora'
  | 'empeora'
  | 'igual'
  | 'no concluyente'
  | 'informativa'
  | 'sin datos'

export interface FilaComparacionExperimento {
  escenario?: string | null
  estrategia?: string | null
  metrica?: string | null
  pares?: number | null
  media_base?: number | null
  media_estrategia?: number | null
  diferencia?: number | null
  diferencia_media?: number | null // compatibilidad con muestras antiguas
  ic95?: number | null
  cambio_pct?: number | null
  veredicto?: VeredictoExperimento | string | null
  [col: string]: string | number | boolean | null | undefined
}

export interface FilaExperimento {
  [col: string]: string | number | boolean | null | undefined
}

export interface Experimento {
  nombre: string
  descripcion: string
  metrica: string
  escenarios: string[]
  estrategias: string[]
  referencia: string | null
  barrido: Record<string, (number | string | boolean)[]>
  resumen: FilaExperimento[] // columnas de resumen.csv: escenario, estrategia, <param...>, n, <metrica>_media/_desv/_ic95, variacion
  comparacion: FilaComparacionExperimento[] // columnas de comparacion.csv: escenario, <param...>, estrategia, metrica, pares, media_base, media_estrategia, diferencia, ic95, cambio_pct, veredicto
  filas: number
  creado: string
}

export interface Actividad {
  id: string
  tipo:
    | 'corrida'
    | 'sesion'
    | 'recomendacion'
    | 'bot_comando'
    | 'publicacion'
    | 'aviso'
  origen: 'servidor' | 'bot' | 'publicador' | 'dashboard'
  mensaje: string
  datos: Record<string, unknown>
  creado: string
  enlace?: string | null
}

export interface EstadoGlobal {
  actualizado: string
  num_corridas: number
  num_experimentos: number
  version: string
}

export interface FlotaConfig {
  cosechadoras: number
  carros: number
}

export interface EvaluacionFlota {
  flota: FlotaConfig
  ganancia_media: number
  ganancia_ic95: number
  costo_cosecha_medio: number
  dias_medios: number
  horas_medias: number
  significativa?: boolean
}

export interface PuntoSensibilidad {
  precio: string
  factor: number
  valor: number
  recomendada: FlotaConfig
  cambia: boolean
}

export interface ResultadoRecomendacion {
  recomendada: FlotaConfig
  mayor_ganancia: number
  empate?: boolean
  flotas: EvaluacionFlota[]
  fuera_de_plazo?: EvaluacionFlota[]
  sensibilidad: PuntoSensibilidad[]
}

export interface RecomendacionGuardada extends ResultadoRecomendacion {
  id: string
  campo: { largo_m: number; ancho_m: number; hectareas?: number }
  creado: string
}
