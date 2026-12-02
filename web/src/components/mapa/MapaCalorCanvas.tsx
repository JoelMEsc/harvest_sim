import { useEffect, useMemo, useRef, useState } from 'react'
import { formatoDecimal } from '@/lib/formato'
import { useTema } from '@/hooks/useTema'
import type { MapaCalor } from '@/types/datos'

interface PropsMapaCalor {
  mapa: MapaCalor
  titulo: string
  descripcion?: string
  escala: 'espera' | 'trafico'
}

function interpolarColor(
  t: number,
  escala: 'espera' | 'trafico',
  esOscuro: boolean,
): string {
  const clamped = Math.max(0, Math.min(1, t))
  if (clamped <= 0) {
    return esOscuro
      ? 'rgba(168, 162, 158, 0.14)'
      : 'rgba(120, 113, 108, 0.14)'
  }
  // Realce perceptual suave para que los valores bajos sigan siendo legibles en tema claro
  const u = Math.pow(clamped, 0.72)
  if (escala === 'espera') {
    // Dorado cálido → Ámbar naranja → Carmesí oscuro (alto contraste sobre claro y oscuro)
    const r = Math.round(253 - u * 78)
    const g = Math.round(212 - u * 186)
    const b = Math.round(78 - u * 54)
    return `rgb(${r}, ${g}, ${b})`
  }
  // Tráfico: Turquesa claro legible → Verde azulado → Azul marino profundo
  const r = Math.round(148 - u * 124)
  const g = Math.round(224 - u * 162)
  const b = Math.round(218 - u * 64)
  return `rgb(${r}, ${g}, ${b})`
}

export function MapaCalorCanvas({
  mapa,
  titulo,
  descripcion,
  escala,
}: PropsMapaCalor) {
  const { temaEfectivo } = useTema()
  const esOscuro = temaEfectivo === 'oscuro'

  const contenedorRef = useRef<HTMLDivElement | null>(null)
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const [anchoContenedor, setAnchoContenedor] = useState(520)
  const [hover, setHover] = useState<{
    x: number
    y: number
    valor: number
  } | null>(null)

  useEffect(() => {
    const el = contenedorRef.current
    if (!el) return
    const medir = () => {
      if (el.clientWidth > 0) setAnchoContenedor(el.clientWidth)
    }
    medir()
    const obs = new ResizeObserver(medir)
    obs.observe(el)
    return () => obs.disconnect()
  }, [])

  const maxValor = useMemo(() => {
    let m = 0
    for (const v of mapa.datos) {
      if (v > m) m = v
    }
    return m
  }, [mapa.datos])

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas || mapa.ancho <= 0 || mapa.alto <= 0) return
    const ctx = canvas.getContext('2d')
    if (!ctx) return

    const maxW = Math.max(220, anchoContenedor - 16)
    let cssW = maxW
    let cssH = (cssW * mapa.alto) / mapa.ancho
    if (cssH > 420) {
      cssH = 420
      cssW = (cssH * mapa.ancho) / mapa.alto
    }
    const cellPx = cssW / mapa.ancho
    const dpr = Math.min(window.devicePixelRatio || 1, 3)

    canvas.width = Math.max(1, Math.round(cssW * dpr))
    canvas.height = Math.max(1, Math.round(cssH * dpr))
    canvas.style.width = `${cssW}px`
    canvas.style.height = `${cssH}px`

    ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
    ctx.clearRect(0, 0, cssW, cssH)

    for (let y = 0; y < mapa.alto; y++) {
      for (let x = 0; x < mapa.ancho; x++) {
        const val = mapa.datos[y * mapa.ancho + x] ?? 0
        const t = maxValor > 0 ? val / maxValor : 0
        ctx.fillStyle = interpolarColor(t, escala, esOscuro)
        ctx.fillRect(x * cellPx, y * cellPx, cellPx + 0.35, cellPx + 0.35)
      }
    }

    if (hover) {
      ctx.strokeStyle = esOscuro ? '#f8fafc' : '#1c1917'
      ctx.lineWidth = 1.6
      ctx.strokeRect(
        hover.x * cellPx + 0.5,
        hover.y * cellPx + 0.5,
        Math.max(1, cellPx - 1),
        Math.max(1, cellPx - 1),
      )
    }
  }, [mapa, maxValor, escala, hover, esOscuro, anchoContenedor])

  const onMouseMove = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const rect = e.currentTarget.getBoundingClientRect()
    const rx = (e.clientX - rect.left) / rect.width
    const ry = (e.clientY - rect.top) / rect.height
    const x = Math.floor(rx * mapa.ancho)
    const y = Math.floor(ry * mapa.alto)
    if (x >= 0 && x < mapa.ancho && y >= 0 && y < mapa.alto) {
      const valor = mapa.datos[y * mapa.ancho + x] ?? 0
      setHover({ x, y, valor })
    } else {
      setHover(null)
    }
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <h4 className="text-sm font-semibold">{titulo}</h4>
          {descripcion && (
            <p className="text-xs text-muted-foreground">{descripcion}</p>
          )}
        </div>
        <div className="font-mono text-xs text-muted-foreground">
          {hover
            ? `Celda (${hover.x}, ${hover.y}): ${formatoDecimal(hover.valor, 1)}`
            : `Máximo: ${formatoDecimal(maxValor, 1)}`}
        </div>
      </div>

      <div
        ref={contenedorRef}
        className="flex w-full items-center justify-center overflow-hidden rounded-lg border bg-muted/30 p-2"
      >
        <canvas
          ref={canvasRef}
          onMouseMove={onMouseMove}
          onMouseLeave={() => setHover(null)}
          className="block cursor-crosshair rounded-sm"
          aria-label={`Mapa de calor: ${titulo}`}
        />
      </div>

      <div className="flex items-center gap-2 text-[11px] text-muted-foreground">
        <span>0</span>
        <div
          className="h-2.5 flex-1 rounded-full border"
          style={{
            background:
              escala === 'espera'
                ? 'linear-gradient(90deg, rgba(120,113,108,0.14), rgb(253,212,78), rgb(225,118,48), rgb(175,26,24))'
                : 'linear-gradient(90deg, rgba(120,113,108,0.14), rgb(148,224,218), rgb(76,142,175), rgb(24,62,154))',
          }}
        />
        <span>{formatoDecimal(maxValor, 1)}</span>
      </div>
    </div>
  )
}
