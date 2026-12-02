import {
  collection,
  doc,
  getDoc,
  getDocs,
  limit as fbLimit,
  onSnapshot,
  orderBy,
  query,
  type Unsubscribe,
} from 'firebase/firestore'
import { db } from '@/lib/firebase'
import {
  ACTIVIDAD_MUESTRA,
  CORRIDAS_MUESTRA,
  ESTADO_GLOBAL_MUESTRA,
  EXPERIMENTOS_MUESTRA,
  RECOMENDACIONES_MUESTRA,
  generarReplayMuestra,
} from '@/dev/muestras'
import type {
  Actividad,
  Corrida,
  EstadoGlobal,
  Experimento,
  RecomendacionGuardada,
  Replay,
} from '@/types/datos'

export const USAR_MUESTRAS =
  import.meta.env.VITE_DATOS_MUESTRA === '1' ||
  import.meta.env.VITE_DATOS_MUESTRA === 'true'

export async function obtenerEstadoGlobal(): Promise<EstadoGlobal | null> {
  if (USAR_MUESTRAS) return ESTADO_GLOBAL_MUESTRA
  const snap = await getDoc(doc(db, 'meta', 'estado'))
  if (!snap.exists()) return null
  return snap.data() as EstadoGlobal
}

/**
 * Lista ligera de corridas (colección `resumenes`: sin series, mapas ni tramos). Sirve para tablas,
 * tarjetas y KPIs; para gráficas de una corrida usa `obtenerCorrida` / `obtenerCorridasPorIds`.
 */
export async function listarCorridas(): Promise<Corrida[]> {
  if (USAR_MUESTRAS) return [...CORRIDAS_MUESTRA]
  const q = query(collection(db, 'resumenes'), orderBy('creado', 'desc'))
  const snap = await getDocs(q)
  return snap.docs.map((d) => ({ ...(d.data() as Corrida), id: d.id }))
}

export async function obtenerCorrida(id: string): Promise<Corrida | null> {
  if (USAR_MUESTRAS) {
    return CORRIDAS_MUESTRA.find((c) => c.id === id) ?? null
  }
  const snap = await getDoc(doc(db, 'corridas', id))
  if (!snap.exists()) return null
  return { ...(snap.data() as Corrida), id: snap.id }
}

export async function obtenerCorridasPorIds(ids: string[]): Promise<Corrida[]> {
  if (ids.length === 0) return []
  const resultados = await Promise.all(ids.map((id) => obtenerCorrida(id)))
  return resultados.filter((c): c is Corrida => c !== null)
}

interface TrozoReplayDoc {
  i: number
  datos: string
}

export async function obtenerReplay(corridaId: string): Promise<Replay | null> {
  if (USAR_MUESTRAS) {
    return generarReplayMuestra(corridaId)
  }
  const q = query(collection(db, 'corridas', corridaId, 'replay'), orderBy('i', 'asc'))
  const snap = await getDocs(q)
  if (snap.empty) return null
  const trozos = snap.docs
    .map((d) => d.data() as TrozoReplayDoc)
    .sort((a, b) => a.i - b.i)
  const raw = trozos.map((t) => t.datos).join('')
  return JSON.parse(raw) as Replay
}

export async function listarExperimentos(): Promise<Experimento[]> {
  if (USAR_MUESTRAS) return [...EXPERIMENTOS_MUESTRA]
  const q = query(collection(db, 'experimentos'), orderBy('creado', 'desc'))
  const snap = await getDocs(q)
  return snap.docs.map((d) => ({
    ...(d.data() as Experimento),
    nombre: (d.data() as Experimento).nombre || d.id,
  }))
}

export async function obtenerExperimento(nombre: string): Promise<Experimento | null> {
  if (USAR_MUESTRAS) {
    return EXPERIMENTOS_MUESTRA.find((e) => e.nombre === nombre) ?? null
  }
  const snap = await getDoc(doc(db, 'experimentos', nombre))
  if (!snap.exists()) return null
  const data = snap.data() as Experimento
  return { ...data, nombre: data.nombre || snap.id }
}

export async function listarRecomendaciones(max = 20): Promise<RecomendacionGuardada[]> {
  if (USAR_MUESTRAS) return [...RECOMENDACIONES_MUESTRA]
  const q = query(
    collection(db, 'recomendaciones'),
    orderBy('creado', 'desc'),
    fbLimit(max),
  )
  const snap = await getDocs(q)
  return snap.docs.map((d) => ({ ...(d.data() as RecomendacionGuardada), id: d.id }))
}

export function suscribirActividad(
  limite: number,
  onDatos: (items: Actividad[]) => void,
  onError?: (err: Error) => void,
): Unsubscribe {
  if (USAR_MUESTRAS) {
    onDatos(ACTIVIDAD_MUESTRA.slice(0, limite))
    return () => {}
  }
  const q = query(
    collection(db, 'actividad'),
    orderBy('creado', 'desc'),
    fbLimit(limite),
  )
  return onSnapshot(
    q,
    (snap) => {
      const items = snap.docs.map((d) => ({
        ...(d.data() as Actividad),
        id: d.id,
      }))
      onDatos(items)
    },
    (err) => {
      if (onError) onError(err)
    },
  )
}
