import { useCallback, useEffect, useReducer, useRef } from 'react'
import { api, construirUrlWs } from '@/lib/api'

export interface MundoVivo {
  ancho: number
  alto: number
  bodega: [number, number]
  bases: Record<string, [number, number]>
  obstaculos: [number, number][]
  fuera_de_campo: [number, number][]
  caminos: [number, number][]
  tamano_celda_m: number | null
  segundos_por_tick: number | null
  grano_por_celda: number
}

export interface AgenteMetaVivo {
  id: string
  tipo: 'COSECHADORA' | 'CARRO'
  capacidad: number
}

export interface AgenteEstadoVivo {
  id: string
  tipo: 'COSECHADORA' | 'CARRO'
  capacidad: number
  x: number
  y: number
  orientacion?: number
  estado: string
  carga: number
  combustible: number | null
}

export interface EventoVivo {
  id: string
  tick: number
  tipo: string
  agente?: string
  detalle: string
  hora: string
}

export interface PuntoHistoriaViva {
  tick: number
  cosechado: number
  entregado: number
  ocio: number
}

export type EstadoConexionWs =
  | 'inactiva'
  | 'conectando'
  | 'conectada'
  | 'cerrada'
  | 'error'

export interface EstadoSesionEnVivo {
  conexion: EstadoConexionWs
  sesionId: string | null
  mundo: MundoVivo | null
  agentesMeta: AgenteMetaVivo[]
  estrategiaActual: string
  escenarioActual: string
  tick: number
  pausada: boolean
  factor: number
  ticksPorS: number
  loMasRapido: boolean
  agentes: AgenteEstadoVivo[]
  celdasCosechadas: [number, number][]
  celdasClaves: ReadonlySet<string>
  cosechadoTotal: number
  entregadoTotal: number
  ocioAcumulado: number
  historia: PuntoHistoriaViva[]
  eventos: EventoVivo[]
  terminada: boolean
  metricasFinales: Record<string, number> | null
  traceUrl: string | null
  error: string | null
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type MensajeWsCrudo = Record<string, any>

type AccionEnVivo =
  | { tipo: 'REINICIAR'; sesionId: string | null }
  | { tipo: 'CONEXION'; estado: EstadoConexionWs; error?: string }
  | { tipo: 'MENSAJE_WS'; datos: MensajeWsCrudo }

const ESTADO_INICIAL: EstadoSesionEnVivo = {
  conexion: 'inactiva',
  sesionId: null,
  mundo: null,
  agentesMeta: [],
  estrategiaActual: '',
  escenarioActual: '',
  tick: 0,
  pausada: false,
  factor: 10,
  ticksPorS: 10,
  loMasRapido: false,
  agentes: [],
  celdasCosechadas: [],
  celdasClaves: new Set<string>(),
  cosechadoTotal: 0,
  entregadoTotal: 0,
  ocioAcumulado: 0,
  historia: [],
  eventos: [],
  terminada: false,
  metricasFinales: null,
  traceUrl: null,
  error: null,
}

function esEstadoOcioso(estado: string): boolean {
  const s = estado.toUpperCase()
  return s.includes('ESPERA') || s.includes('OCIOS') || s.includes('BLOQUE')
}

function aplicarTick(
  state: EstadoSesionEnVivo,
  msg: MensajeWsCrudo,
): EstadoSesionEnVivo {
  const tick = typeof msg.tick === 'number' ? msg.tick : state.tick + 1
  const metaMap = new Map(state.agentesMeta.map((a) => [a.id, a]))

  const agentesCrudos = Array.isArray(msg.agentes) ? msg.agentes : []
  let deltaOcio = 0
  const agentes: AgenteEstadoVivo[] = agentesCrudos.map((a: MensajeWsCrudo) => {
    const id = String(a.id ?? '')
    const meta = metaMap.get(id)
    const tipo: 'COSECHADORA' | 'CARRO' =
      meta?.tipo ?? (id.toUpperCase().startsWith('C') ? 'COSECHADORA' : 'CARRO')
    const estado = String(a.estado ?? 'ACTIVO')
    if (tipo === 'COSECHADORA' && esEstadoOcioso(estado)) {
      deltaOcio += 1
    }
    const pose = a.pose && typeof a.pose === 'object' ? a.pose : {}
    return {
      id,
      tipo,
      capacidad: meta?.capacidad ?? 100,
      x: Number(pose.x ?? a.x ?? 0),
      y: Number(pose.y ?? a.y ?? 0),
      orientacion:
        typeof pose.orientacion === 'number' ? pose.orientacion : undefined,
      estado,
      carga: Number(a.carga ?? 0),
      combustible: typeof a.combustible === 'number' ? a.combustible : null,
    }
  })

  const cambios = Array.isArray(msg.cambios) ? msg.cambios : []
  let nuevasCeldas: [number, number][] | null = null
  let nuevasClaves: Set<string> | null = null
  let cosechadoTotal = state.cosechadoTotal
  let entregadoTotal = state.entregadoTotal
  let estrategiaActual = state.estrategiaActual
  const nuevosEventos: EventoVivo[] = []
  const granoCelda = state.mundo?.grano_por_celda ?? 1

  for (let i = 0; i < cambios.length; i++) {
    const ev = cambios[i] as MensajeWsCrudo
    const tipoEv = String(ev.tipo ?? '')
    if (tipoEv === 'CELDA_COSECHADA' && Array.isArray(ev.celda) && ev.celda.length >= 2) {
      const cx = Number(ev.celda[0])
      const cy = Number(ev.celda[1])
      const clave = `${cx},${cy}`
      const setActual = nuevasClaves ?? state.celdasClaves
      if (!setActual.has(clave)) {
        if (!nuevasClaves) nuevasClaves = new Set(state.celdasClaves)
        nuevasClaves.add(clave)
        if (!nuevasCeldas) nuevasCeldas = [...state.celdasCosechadas]
        nuevasCeldas.push([cx, cy])
      }
      cosechadoTotal += granoCelda
    } else if (tipoEv === 'DEPOSITO') {
      const cant = Number(ev.cantidad ?? 0)
      entregadoTotal =
        typeof ev.entregado_total === 'number'
          ? ev.entregado_total
          : entregadoTotal + cant
      nuevosEventos.push({
        id: `${tick}-dep-${i}-${Math.random().toString(36).slice(2, 6)}`,
        tick,
        tipo: 'DEPOSITO',
        agente: ev.agente ? String(ev.agente) : undefined,
        detalle: `Depósito de ${cant} u. en bodega (acumulado: ${entregadoTotal})`,
        hora: new Date().toISOString(),
      })
    } else if (tipoEv === 'RESTRICCION') {
      nuevosEventos.push({
        id: `${tick}-res-${i}-${Math.random().toString(36).slice(2, 6)}`,
        tick,
        tipo: 'RESTRICCION',
        agente: ev.agente ? String(ev.agente) : undefined,
        detalle: `${String(ev.regla ?? 'Regla')}: ${String(ev.detalle ?? '')}`,
        hora: new Date().toISOString(),
      })
    } else if (tipoEv === 'COMANDO') {
      const cmd = String(ev.comando ?? '')
      if (cmd === 'estrategia' && ev.parametros?.nombre) {
        estrategiaActual = String(ev.parametros.nombre)
      }
      nuevosEventos.push({
        id: `${tick}-cmd-${i}-${Math.random().toString(36).slice(2, 6)}`,
        tick,
        tipo: 'COMANDO',
        agente: ev.origen ? String(ev.origen) : 'dashboard',
        detalle: `Comando "${cmd}" ${ev.parametros ? JSON.stringify(ev.parametros) : ''}`,
        hora: new Date().toISOString(),
      })
    }
  }

  const ocioAcumulado = state.ocioAcumulado + deltaOcio

  const ultimoPunto = state.historia[state.historia.length - 1]
  let historia = state.historia
  if (!ultimoPunto || tick - ultimoPunto.tick >= 5) {
    const punto: PuntoHistoriaViva = {
      tick,
      cosechado: Math.round(cosechadoTotal),
      entregado: Math.round(entregadoTotal),
      ocio: ocioAcumulado,
    }
    historia =
      state.historia.length >= 240
        ? [...state.historia.slice(state.historia.length - 239), punto]
        : [...state.historia, punto]
  }

  const eventos =
    nuevosEventos.length > 0
      ? [...nuevosEventos.reverse(), ...state.eventos].slice(0, 150)
      : state.eventos

  return {
    ...state,
    tick,
    agentes: agentes.length > 0 ? agentes : state.agentes,
    celdasCosechadas: nuevasCeldas ?? state.celdasCosechadas,
    celdasClaves: nuevasClaves ?? state.celdasClaves,
    cosechadoTotal,
    entregadoTotal,
    ocioAcumulado,
    estrategiaActual,
    historia,
    eventos,
  }
}

function estadoEnVivoReducer(
  state: EstadoSesionEnVivo,
  action: AccionEnVivo,
): EstadoSesionEnVivo {
  switch (action.tipo) {
    case 'REINICIAR':
      return {
        ...ESTADO_INICIAL,
        celdasClaves: new Set<string>(),
        sesionId: action.sesionId,
        conexion: action.sesionId ? 'conectando' : 'inactiva',
      }

    case 'CONEXION':
      return {
        ...state,
        conexion: action.estado,
        error: action.error ?? state.error,
      }

    case 'MENSAJE_WS': {
      const msg = action.datos
      const tipo = String(msg.tipo ?? '')

      if (tipo === 'cabecera') {
        const m = msg.mundo ?? {}
        const mundo: MundoVivo = {
          ancho: Number(m.ancho ?? 20),
          alto: Number(m.alto ?? 20),
          bodega: Array.isArray(m.bodega)
            ? [Number(m.bodega[0]), Number(m.bodega[1])]
            : [0, 0],
          bases: m.bases && typeof m.bases === 'object' ? m.bases : {},
          obstaculos: Array.isArray(m.obstaculos) ? m.obstaculos : [],
          fuera_de_campo: Array.isArray(m.fuera_de_campo)
            ? m.fuera_de_campo
            : [],
          caminos: Array.isArray(m.caminos) ? m.caminos : [],
          tamano_celda_m:
            typeof m.tamano_celda_m === 'number' ? m.tamano_celda_m : null,
          segundos_por_tick:
            typeof m.segundos_por_tick === 'number'
              ? m.segundos_por_tick
              : null,
          grano_por_celda:
            typeof m.grano_por_celda === 'number' ? m.grano_por_celda : 1,
        }

        const agentesMeta: AgenteMetaVivo[] = Array.isArray(msg.agentes)
          ? msg.agentes.map((a: MensajeWsCrudo) => ({
              id: String(a.id ?? ''),
              tipo:
                String(a.tipo ?? '').toUpperCase() === 'COSECHADORA'
                  ? 'COSECHADORA'
                  : 'CARRO',
              capacidad: Number(a.capacidad ?? 100),
            }))
          : []

        const cfg = msg.config && typeof msg.config === 'object' ? msg.config : {}
        return {
          ...state,
          mundo,
          agentesMeta,
          celdasCosechadas: [],
          celdasClaves: new Set<string>(),
          estrategiaActual: String(cfg.estrategia ?? state.estrategiaActual),
          escenarioActual: String(cfg.escenario ?? state.escenarioActual),
          error: null,
        }
      }

      if (tipo === 'tick') {
        return aplicarTick(state, msg)
      }

      if (tipo === 'ticks' && Array.isArray(msg.ticks)) {
        let siguiente = state
        for (const item of msg.ticks) {
          if (item && typeof item === 'object') {
            siguiente = aplicarTick(siguiente, item)
          }
        }
        return siguiente
      }

      if (tipo === 'estado') {
        return {
          ...state,
          pausada:
            typeof msg.pausada === 'boolean' ? msg.pausada : state.pausada,
          ticksPorS:
            typeof msg.ticks_por_s === 'number'
              ? msg.ticks_por_s
              : state.ticksPorS,
          factor: typeof msg.factor === 'number' ? msg.factor : state.factor,
          tick: typeof msg.tick === 'number' ? msg.tick : state.tick,
          loMasRapido:
            typeof msg.lo_mas_rapido === 'boolean'
              ? msg.lo_mas_rapido
              : state.loMasRapido,
        }
      }

      if (tipo === 'comando') {
        if (msg.error) {
          return {
            ...state,
            eventos: [
              {
                id: `cmderr-${Date.now()}`,
                tick: state.tick,
                tipo: 'RESTRICCION',
                agente: 'servidor',
                detalle: `Error en comando: ${String(msg.error)}`,
                hora: new Date().toISOString(),
              },
              ...state.eventos,
            ].slice(0, 150),
          }
        }
        return {
          ...state,
          eventos: [
            {
              id: `cmdok-${Date.now()}-${Math.random().toString(36).slice(2, 5)}`,
              tick:
                typeof msg.aplicado_en_tick === 'number'
                  ? msg.aplicado_en_tick
                  : state.tick,
              tipo: 'COMANDO',
              agente: 'servidor',
              detalle: `Comando "${String(msg.comando ?? '')}" aplicado en tick ${String(msg.aplicado_en_tick ?? state.tick)}`,
              hora: new Date().toISOString(),
            },
            ...state.eventos,
          ].slice(0, 150),
        }
      }

      if (tipo === 'fin') {
        return {
          ...state,
          terminada: true,
          pausada: true,
          metricasFinales:
            msg.metricas && typeof msg.metricas === 'object'
              ? (msg.metricas as Record<string, number>)
              : null,
          traceUrl: typeof msg.trace_url === 'string' ? msg.trace_url : null,
          eventos: [
            {
              id: `fin-${Date.now()}`,
              tick: state.tick,
              tipo: 'COMANDO',
              agente: 'servidor',
              detalle: 'Simulación finalizada.',
              hora: new Date().toISOString(),
            },
            ...state.eventos,
          ].slice(0, 150),
        }
      }

      if (tipo === 'error') {
        return {
          ...state,
          error: String(msg.mensaje ?? 'Error desconocido del servidor'),
        }
      }

      return state
    }
  }
}

export function useSesionEnVivo(sesionId: string | null) {
  const wsRef = useRef<WebSocket | null>(null)
  const [estado, dispatch] = useReducer(estadoEnVivoReducer, ESTADO_INICIAL)

  useEffect(() => {
    if (!sesionId) {
      dispatch({ tipo: 'REINICIAR', sesionId: null })
      return
    }

    dispatch({ tipo: 'REINICIAR', sesionId })
    const url = construirUrlWs(`/ws/sesiones/${encodeURIComponent(sesionId)}`)
    const ws = new WebSocket(url)
    wsRef.current = ws

    ws.onopen = () => {
      dispatch({ tipo: 'CONEXION', estado: 'conectada' })
    }

    ws.onmessage = (event) => {
      try {
        const parsed = JSON.parse(String(event.data)) as MensajeWsCrudo
        dispatch({ tipo: 'MENSAJE_WS', datos: parsed })
      } catch {
        // Ignorar trama malformada
      }
    }

    ws.onerror = () => {
      dispatch({
        tipo: 'CONEXION',
        estado: 'error',
        error: 'No se pudo conectar al WebSocket de la sesión.',
      })
    }

    ws.onclose = () => {
      dispatch({ tipo: 'CONEXION', estado: 'cerrada' })
    }

    return () => {
      wsRef.current = null
      if (
        ws.readyState === WebSocket.OPEN ||
        ws.readyState === WebSocket.CONNECTING
      ) {
        ws.close()
      }
    }
  }, [sesionId])

  const enviarComando = useCallback(
    async (
      comando: 'pausar' | 'reanudar' | 'velocidad' | 'estrategia',
      parametros: Record<string, unknown> = {},
    ) => {
      const ws = wsRef.current
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(
          JSON.stringify({
            tipo: 'comando',
            comando,
            parametros,
            origen: 'dashboard',
          }),
        )
        return
      }
      if (sesionId) {
        await api.enviarComandoSesion(sesionId, comando, parametros)
      }
    },
    [sesionId],
  )

  return {
    estado,
    enviarComando,
  }
}
