import { useEffect, useMemo, useState, type ReactNode } from 'react'
import {
  TemaContext,
  type ContextoTema,
  type Tema,
} from '@/hooks/useTema'

const CLAVE_TEMA = 'harvest_sim_tema'

function leerTemaInicial(): Tema {
  try {
    const guardado = window.localStorage.getItem(CLAVE_TEMA)
    if (guardado === 'claro' || guardado === 'oscuro' || guardado === 'sistema') {
      return guardado
    }
  } catch {
    // localStorage no disponible
  }
  return 'sistema'
}

function prefiereOscuroSistema(): boolean {
  if (typeof window === 'undefined' || !window.matchMedia) return false
  return window.matchMedia('(prefers-color-scheme: dark)').matches
}

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [tema, setTema] = useState<Tema>(leerTemaInicial)
  const [sistemaOscuro, setSistemaOscuro] = useState<boolean>(prefiereOscuroSistema)

  useEffect(() => {
    const mq = window.matchMedia('(prefers-color-scheme: dark)')
    const onChange = (ev: MediaQueryListEvent) => setSistemaOscuro(ev.matches)
    mq.addEventListener('change', onChange)
    return () => mq.removeEventListener('change', onChange)
  }, [])

  const temaEfectivo: 'claro' | 'oscuro' =
    tema === 'sistema' ? (sistemaOscuro ? 'oscuro' : 'claro') : tema

  useEffect(() => {
    const root = document.documentElement
    root.classList.toggle('dark', temaEfectivo === 'oscuro')
  }, [temaEfectivo])

  const value = useMemo<ContextoTema>(() => {
    const establecerTema = (nuevo: Tema) => {
      setTema(nuevo)
      try {
        window.localStorage.setItem(CLAVE_TEMA, nuevo)
      } catch {
        // ignorar errores de almacenamiento
      }
    }
    const alternarTema = () => {
      establecerTema(temaEfectivo === 'oscuro' ? 'claro' : 'oscuro')
    }
    return { tema, temaEfectivo, establecerTema, alternarTema }
  }, [tema, temaEfectivo])

  return <TemaContext.Provider value={value}>{children}</TemaContext.Provider>
}
