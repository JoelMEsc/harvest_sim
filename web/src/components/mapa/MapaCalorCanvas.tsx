import { useEffect, useMemo, useRef, useState } from 'react'
import { formatoDecimal } from '@/lib/formato'
import type { MapaCalor } from '@/types/datos'

interface PropsMapaCalor {
  mapa: MapaCalor
  titulo: string
  descripcion?: string
  escala: 'espera' | 'trafico'
}

function interpolarColor(t: number, escala: 'espera' | 'trafico'): string {
  const clamped = Math.max(0, Math.min(1, t))
  if (clamped === 0) return 'rgba(120, 113, 108, 0.12)'
  if (escala === 'espera') {
    // Crema → Ámbar → Terracota → Rojo oscuro
    const r = Math.round(254 - clamped * 74)
    const g = Math.round(240 - clamped * 204)
    const b = Math.round(138 - clamped * 116)
    return `rgb(${r}, ${g}, ${b})`
  }
  // Tráfico: Menta muy claro → Verde oliva → Azul petróleo profundo
  const r = Math.round(226 - clamped * 205)
  const g = Math.round(242 - clamped * 155)
  const b = Math.round(234 - clamped * 74)
  return `rgb(${r}, ${g}, ${b})`
}

export function MapaCalorCanvas({
  mapa,
  titulo,
  descripcion,
  escala,
}: PropsMapaCalor) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const [hover, setHover] = useState<{
    x: number
    y: number
    valor: number
  } | null>(null)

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

    const cellPx = Math.max(5, Math.min(14, Math.floor(640 / Math.max(mapa.ancho, mapa.alto))))
    const w = mapa.ancho * cellPx
    const h = mapa.alto * cellPx
    const dpr = Math.min(window.devicePixelRatio || 1, 2)

    canvas.width = w * dpr
    canvas.height = h * dpr
    canvas.style.width = '100%'
    canvas.style.aspectRatio = `${mapa.ancho} / ${mapa.alto}`

    ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
    ctx.clearRect(0, 0, w, h)

    for (let y = 0; y < mapa.alto; y++) {
      for (let x = 0; x < mapa.ancho; x++) {
        const val = mapa.datos[y * mapa.ancho + x] ?? 0
        const t = maxValor > 0 ? val / maxValor : 0
        ctx.fillStyle = interpolarColor(t, escala)
        ctx.fillRect(x * cellPx, y * cellPx, cellPx, cellPx)
      }
    }

    if (hover) {
      ctx.strokeStyle = '#1c1917'
      ctx.lineWidth = 1.5
      ctx.strokeRect(
        hover.x * cellPx + 0.5,
        hover.y * cellPx + 0.5,
        cellPx - 1,
        cellPx - 1,
      )
    }
  }, [mapa, maxValor, escala, hover])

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

      <div className="overflow-hidden rounded-lg border bg-muted/20 p-2">
        <canvas
          ref={canvasRef}
          onMouseMove={onMouseMove}
          onMouseLeave={() => setHover(null)}
          className="block max-h-[420px] w-full cursor-crosshair rounded-sm object-contain"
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
                ? 'linear-gradient(90deg, rgba(120,113,108,0.12), rgb(254,240,138), rgb(217,119,6), rgb(180,36,22))'
                : 'linear-gradient(90deg, rgba(120,113,108,0.12), rgb(180,220,196), rgb(90,150,145), rgb(21,87,160))',
          }}
        />
        <span>{formatoDecimal(maxValor, 1)}</span>
      </div>
    </div>
  )
}
