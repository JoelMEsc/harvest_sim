import { useEffect, useSyncExternalStore } from 'react'
import {
  api,
  guardarBaseApi,
  obtenerBaseApi,
  type SaludServidor,
} from '@/lib/api'

export type EstadoServidor = 'verificando' | 'conectado' | 'apagado'

interface SnapshotServidor {
  base: string
  estado: EstadoServidor
  salud: SaludServidor | null
  ultimoChequeo: string | null
}

let snapshot: SnapshotServidor = {
  base: obtenerBaseApi(),
  estado: 'verificando',
  salud: null,
  ultimoChequeo: null,
}

const listeners = new Set<() => void>()
let timerId: number | null = null
let enVuelo = false

function emitir() {
  for (const fn of listeners) fn()
}

export async function verificarSaludAhora(): Promise<void> {
  if (enVuelo) return
  enVuelo = true
  const baseActual = snapshot.base
  try {
    const salud = await api.salud(baseActual)
    if (snapshot.base === baseActual) {
      snapshot = {
        ...snapshot,
        estado: 'conectado',
        salud,
        ultimoChequeo: new Date().toISOString(),
      }
      emitir()
    }
  } catch {
    if (snapshot.base === baseActual) {
      snapshot = {
        ...snapshot,
        estado: 'apagado',
        salud: null,
        ultimoChequeo: new Date().toISOString(),
      }
      emitir()
    }
  } finally {
    enVuelo = false
  }
}

export function actualizarBaseServidor(nuevaUrl: string): void {
  const limpia = guardarBaseApi(nuevaUrl)
  snapshot = {
    base: limpia,
    estado: 'verificando',
    salud: null,
    ultimoChequeo: null,
  }
  emitir()
  void verificarSaludAhora()
}

function suscribir(listener: () => void): () => void {
  listeners.add(listener)
  if (listeners.size === 1) {
    void verificarSaludAhora()
    timerId = window.setInterval(() => {
      void verificarSaludAhora()
    }, 5000)
  }
  return () => {
    listeners.delete(listener)
    if (listeners.size === 0 && timerId !== null) {
      window.clearInterval(timerId)
      timerId = null
    }
  }
}

function getSnapshot(): SnapshotServidor {
  return snapshot
}

export function useServidorLocal() {
  const estado = useSyncExternalStore(suscribir, getSnapshot, getSnapshot)

  useEffect(() => {
    // Asegura una lectura inicial si se montó en modo SSR/hidratación
    if (estado.ultimoChequeo === null && !enVuelo) {
      void verificarSaludAhora()
    }
  }, [estado.ultimoChequeo])

  return {
    ...estado,
    conectado: estado.estado === 'conectado',
    cambiarBase: actualizarBaseServidor,
    reintentar: verificarSaludAhora,
  }
}
