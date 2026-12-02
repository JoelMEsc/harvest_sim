import type { Economia, Estrategia, ResultadoRecomendacion } from '@/types/datos'

const CLAVE_BASE_API = 'harvest_sim_api_url'
const BASE_DEFECTO =
  (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/+$/, '') ||
  'http://127.0.0.1:8000'

export function obtenerBaseApi(): string {
  try {
    const guardada = window.localStorage.getItem(CLAVE_BASE_API)
    if (guardada && guardada.trim().length > 0) {
      return guardada.trim().replace(/\/+$/, '')
    }
  } catch {
    // localStorage no disponible
  }
  return BASE_DEFECTO
}

export function guardarBaseApi(url: string): string {
  const limpia = (url.trim() || BASE_DEFECTO).replace(/\/+$/, '')
  try {
    window.localStorage.setItem(CLAVE_BASE_API, limpia)
  } catch {
    // ignorar en entornos restringidos
  }
  return limpia
}

export function construirUrlWs(rutaRelativaOAbsoluta: string, base?: string): string {
  if (rutaRelativaOAbsoluta.startsWith('ws://') || rutaRelativaOAbsoluta.startsWith('wss://')) {
    return rutaRelativaOAbsoluta
  }
  const httpBase = (base ?? obtenerBaseApi()).replace(/\/+$/, '')
  const wsBase = httpBase.replace(/^https:/i, 'wss:').replace(/^http:/i, 'ws:')
  const ruta = rutaRelativaOAbsoluta.startsWith('/')
    ? rutaRelativaOAbsoluta
    : `/${rutaRelativaOAbsoluta}`
  return `${wsBase}${ruta}`
}

export class ErrorApi extends Error {
  status: number
  detalle?: unknown
  constructor(status: number, mensaje: string, detalle?: unknown) {
    super(mensaje)
    this.name = 'ErrorApi'
    this.status = status
    this.detalle = detalle
  }
}

async function fetchJson<T>(
  ruta: string,
  init?: RequestInit & { base?: string; timeoutMs?: number },
): Promise<T> {
  const base = (init?.base ?? obtenerBaseApi()).replace(/\/+$/, '')
  const controller = new AbortController()
  const timeout = init?.timeoutMs ?? 60_000
  const timer = window.setTimeout(() => controller.abort(), timeout)

  try {
    const res = await fetch(`${base}${ruta}`, {
      ...init,
      headers: {
        'Content-Type': 'application/json',
        ...(init?.headers ?? {}),
      },
      signal: init?.signal ?? controller.signal,
    })

    if (!res.ok) {
      let msg = `Error HTTP ${res.status}`
      let detalle: unknown
      try {
        detalle = await res.json()
        if (detalle && typeof detalle === 'object' && 'detail' in detalle) {
          const d = (detalle as { detail: unknown }).detail
          msg = typeof d === 'string' ? d : JSON.stringify(d)
        }
      } catch {
        // cuerpo no es JSON
      }
      throw new ErrorApi(res.status, msg, detalle)
    }

    if (res.status === 204) {
      return undefined as T
    }
    return (await res.json()) as T
  } finally {
    window.clearTimeout(timer)
  }
}

export interface SaludServidor {
  estado: string
  schema_version?: string
  simulador?: string
}

export interface EscenarioInfo {
  nombre: string
  titulo: string
  descripcion: string
  grupo: string
  orden?: number
  recomendado?: boolean
  duracion_aprox_s?: number
  con_azar?: boolean
  estrategia_sugerida?: string
  estrategias?: string[]
  parametros: {
    ancho?: number
    alto?: number
    num_cosechadoras?: number
    num_carros?: number
    [k: string]: unknown
  }
}

export interface CatalogoEscenarios {
  escenarios: EscenarioInfo[]
  estrategias: string[]
  grupos: Record<string, string>
  estrategias_info: Record<string, { titulo: string; descripcion: string }>
}

export interface LimitesCampo {
  lado_minimo_m: number
  hectareas_max: number
  hectareas_por_defecto: number
  max_cosechadoras: number
  max_carros: number
  plazo_dias_max: number
  jornada_h: number
  modos_de_cobro: ('hora' | 'dia' | 'ha')[]
  precios: Record<string, number>
}

export interface SolicitudSimulacionEscenario {
  escenario: string
  estrategia: Estrategia | string
  seed: number
}

export interface SolicitudSimulacionCampo {
  campo: { largo_m: number; ancho_m: number }
  cosechadoras: number
  carros: number
  seed: number
  estrategia: Estrategia | string
}

export interface RespuestaSimulacion {
  metricas: Record<string, number>
  reales?: Record<string, number> | null
  economia?: Economia | null
  config?: Record<string, unknown>
  id?: string
  [k: string]: unknown
}

export interface SolicitudRecomendacion {
  campo: { largo_m: number; ancho_m: number }
  plazo_dias?: number
  max_cosechadoras: number
  max_carros: number
  seeds: number
  max_candidatas: number
  modo: 'hora' | 'dia' | 'ha'
}

export interface JobRecomendacion {
  id: string
  estado: 'pendiente' | 'corriendo' | 'terminada' | 'error'
  avance?: { hechas: number; total: number }
  resultado?: ResultadoRecomendacion
  error?: string
}

export interface SesionResumen {
  id: string
  escenario: string
  estrategia?: string
  tick: number
  estado: 'corriendo' | 'pausada' | 'terminada'
  observadores: number
}

export interface RespuestaCrearSesion {
  id: string
  ws: string
}

export const api = {
  salud(base?: string) {
    return fetchJson<SaludServidor>('/api/salud', { base, timeoutMs: 3500 })
  },

  escenarios() {
    return fetchJson<CatalogoEscenarios>('/api/escenarios', { timeoutMs: 10_000 })
  },

  limitesCampo() {
    return fetchJson<LimitesCampo>('/api/campos/limites', { timeoutMs: 10_000 })
  },

  simular(body: SolicitudSimulacionEscenario | SolicitudSimulacionCampo) {
    return fetchJson<RespuestaSimulacion>('/api/simulaciones', {
      method: 'POST',
      body: JSON.stringify(body),
      timeoutMs: 180_000,
    })
  },

  economia(
    body: (SolicitudSimulacionEscenario | SolicitudSimulacionCampo) & {
      modo: 'hora' | 'dia' | 'ha'
    },
  ) {
    return fetchJson<Economia>('/api/economia', {
      method: 'POST',
      body: JSON.stringify(body),
      timeoutMs: 180_000,
    })
  },

  iniciarRecomendacion(body: SolicitudRecomendacion) {
    return fetchJson<JobRecomendacion>('/api/recomendaciones', {
      method: 'POST',
      body: JSON.stringify(body),
      timeoutMs: 30_000,
    })
  },

  estadoRecomendacion(id: string) {
    return fetchJson<JobRecomendacion>(`/api/recomendaciones/${encodeURIComponent(id)}`, {
      timeoutMs: 15_000,
    })
  },

  publicar(body: { corrida?: string; trace?: unknown }) {
    return fetchJson<{ id: string }>('/api/publicar', {
      method: 'POST',
      body: JSON.stringify(body),
      timeoutMs: 60_000,
    })
  },

  listarSesiones() {
    return fetchJson<{ sesiones: SesionResumen[] }>('/api/sesiones', {
      timeoutMs: 10_000,
    })
  },

  crearSesion(body: {
    escenario: string
    estrategia: string
    seed: number
    factor: number
  }) {
    return fetchJson<RespuestaCrearSesion>('/api/sesiones', {
      method: 'POST',
      body: JSON.stringify(body),
      timeoutMs: 15_000,
    })
  },

  enviarComandoSesion(
    id: string,
    comando: string,
    parametros: Record<string, unknown> = {},
  ) {
    return fetchJson<{ aplicado_en_tick: number }>(
      `/api/sesiones/${encodeURIComponent(id)}/comandos`,
      {
        method: 'POST',
        body: JSON.stringify({ comando, parametros, origen: 'dashboard' }),
        timeoutMs: 10_000,
      },
    )
  },

  eliminarSesion(id: string) {
    return fetchJson<void>(`/api/sesiones/${encodeURIComponent(id)}`, {
      method: 'DELETE',
      timeoutMs: 10_000,
    })
  },
}
