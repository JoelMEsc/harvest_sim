import { createContext, useContext } from 'react'

export type Tema = 'claro' | 'oscuro' | 'sistema'

export interface ContextoTema {
  tema: Tema
  temaEfectivo: 'claro' | 'oscuro'
  establecerTema: (nuevo: Tema) => void
  alternarTema: () => void
}

export const TemaContext = createContext<ContextoTema | null>(null)

export function useTema(): ContextoTema {
  const ctx = useContext(TemaContext)
  if (!ctx) {
    throw new Error('useTema debe usarse dentro de ThemeProvider')
  }
  return ctx
}
