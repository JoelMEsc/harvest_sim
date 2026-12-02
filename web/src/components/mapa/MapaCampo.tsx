import { useEffect, useMemo, useRef, useState } from 'react'
import { etiquetaEstadoAgente } from '@/lib/estadosAgente'

export interface MundoMapa {
  ancho: number
  alto: number
  bodega: [number, number]
  bases: Record<string, [number, number]>
  obstaculos: [number, number][]
  fuera_de_campo: [number, number][]
  caminos: [number, number][]
}

export interface AgenteMapa {
  id: string
  tipo: 'COSECHADORA' | 'CARRO'
  capacidad: number
  x: number
  y: number
  estado: string
  carga: number
}

interface PropsMapaCampo {
  mundo: MundoMapa
  celdasCosechadas: [number, number][]
  agentes: AgenteMapa[]
  alturaMax?: number
}

export function MapaCampo({
  mundo,
  celdasCosechadas,
  agentes,
  alturaMax = 500,
}: PropsMapaCampo) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const [hoverTexto, setHoverTexto] = useState<string | null>(null)

  const sets = useMemo(() => {
    const obstaculos = new Set(mundo.obstaculos.map(([x, y]) => `${x},${y}`))
    const fuera = new Set(mundo.fuera_de_campo.map(([x, y]) => `${x},${y}`))
    const caminos = new Set(mundo.caminos.map(([x, y]) => `${x},${y}`))
    return { obstaculos, fuera, caminos }
  }, [mundo])

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas || mundo.ancho <= 0 || mundo.alto <= 0) return
    const ctx = canvas.getContext('2d')
    if (!ctx) return

    const cellPx = Math.max(
      6,
      Math.min(18, Math.floor(820 / Math.max(mundo.ancho, mundo.alto))),
    )
    const w = mundo.ancho * cellPx
    const h = mundo.alto * cellPx
    const dpr = Math.min(window.devicePixelRatio || 1, 2)

    canvas.width = w * dpr
    canvas.height = h * dpr
    canvas.style.aspectRatio = `${mundo.ancho} / ${mundo.alto}`

    ctx.setTransform(dpr, 0, 0, dpr, 0, 0)

    // 1. Fondo: cultivo de maíz por cosechar
    ctx.fillStyle = '#d9e3a8'
    ctx.fillRect(0, 0, w, h)

    // 2. Fuera de campo
    ctx.fillStyle = '#e7e5e4'
    for (const [x, y] of mundo.fuera_de_campo) {
      ctx.fillRect(x * cellPx, y * cellPx, cellPx, cellPx)
    }

    // 3. Celdas ya cosechadas (tierra labrada suave)
    ctx.fillStyle = '#c4a984'
    for (const [x, y] of celdasCosechadas) {
      ctx.fillRect(x * cellPx, y * cellPx, cellPx, cellPx)
    }

    // 4. Caminos
    ctx.fillStyle = '#a8a29e'
    for (const [x, y] of mundo.caminos) {
      ctx.fillRect(x * cellPx, y * cellPx, cellPx, cellPx)
    }

    // 5. Obstáculos
    ctx.fillStyle = '#44403c'
    for (const [x, y] of mundo.obstaculos) {
      ctx.fillRect(x * cellPx, y * cellPx, cellPx, cellPx)
    }

    // 6. Cuadrícula sutil si las celdas son suficientemente grandes
    if (cellPx >= 8) {
      ctx.strokeStyle = 'rgba(41, 37, 36, 0.08)'
      ctx.lineWidth = 0.5
      for (let x = 0; x <= mundo.ancho; x++) {
        ctx.beginPath()
        ctx.moveTo(x * cellPx, 0)
        ctx.lineTo(x * cellPx, h)
        ctx.stroke()
      }
      for (let y = 0; y <= mundo.alto; y++) {
        ctx.beginPath()
        ctx.moveTo(0, y * cellPx)
        ctx.lineTo(w, y * cellPx)
        ctx.stroke()
      }
    }

    // 7. Bases de agentes
    for (const [id, [bx, by]] of Object.entries(mundo.bases)) {
      ctx.strokeStyle = '#78716c'
      ctx.lineWidth = 1.5
      ctx.strokeRect(
        bx * cellPx + 1,
        by * cellPx + 1,
        cellPx - 2,
        cellPx - 2,
      )
      if (cellPx >= 10) {
        ctx.fillStyle = '#57534e'
        ctx.font = `600 ${Math.max(7, cellPx * 0.5)}px sans-serif`
        ctx.textAlign = 'center'
        ctx.textBaseline = 'middle'
        ctx.fillText(id, (bx + 0.5) * cellPx, (by + 0.5) * cellPx)
      }
    }

    // 8. Bodega (acento ámbar oscuro + techo)
    const [box, boy] = mundo.bodega
    ctx.fillStyle = '#b45309'
    ctx.fillRect(
      box * cellPx - cellPx * 0.25,
      boy * cellPx - cellPx * 0.25,
      cellPx * 1.5,
      cellPx * 1.5,
    )
    ctx.strokeStyle = '#fef3c7'
    ctx.lineWidth = 1.5
    ctx.strokeRect(
      box * cellPx - cellPx * 0.25,
      boy * cellPx - cellPx * 0.25,
      cellPx * 1.5,
      cellPx * 1.5,
    )

    // 9. Agentes (cosechadoras en verde maíz, carros en azul tolva, con indicador de carga)
    for (const a of agentes) {
      const cx = (a.x + 0.5) * cellPx
      const cy = (a.y + 0.5) * cellPx
      const radio = Math.max(4.5, cellPx * 0.62)
      const pctCarga =
        a.capacidad > 0 ? Math.max(0, Math.min(1, a.carga / a.capacidad)) : 0
      const esperando =
        a.estado.toUpperCase().includes('ESPERA') ||
        a.estado.toUpperCase().includes('BLOQ')

      // Halo rojo si está esperando/bloqueado
      if (esperando) {
        ctx.beginPath()
        ctx.arc(cx, cy, radio + 3, 0, Math.PI * 2)
        ctx.fillStyle = 'rgba(220, 38, 38, 0.28)'
        ctx.fill()
      }

      // Cuerpo del agente
      ctx.beginPath()
      ctx.arc(cx, cy, radio, 0, Math.PI * 2)
      ctx.fillStyle = a.tipo === 'COSECHADORA' ? '#3f6212' : '#0369a1'
      ctx.fill()
      ctx.lineWidth = 1.6
      ctx.strokeStyle = '#ffffff'
      ctx.stroke()

      // Arco de carga (ámbar dorado)
      if (pctCarga > 0.01) {
        ctx.beginPath()
        ctx.arc(
          cx,
          cy,
          radio + 1.5,
          -Math.PI / 2,
          -Math.PI / 2 + Math.PI * 2 * pctCarga,
        )
        ctx.strokeStyle = '#f59e0b'
        ctx.lineWidth = 2.4
        ctx.stroke()
      }

      // Etiqueta del ID
      ctx.fillStyle = '#ffffff'
      ctx.font = `700 ${Math.max(8, Math.round(radio * 0.95))}px sans-serif`
      ctx.textAlign = 'center'
      ctx.textBaseline = 'middle'
      ctx.fillText(a.id, cx, cy + 0.5)
    }
  }, [mundo, celdasCosechadas, agentes])

  const onMouseMove = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const rect = e.currentTarget.getBoundingClientRect()
    const rx = (e.clientX - rect.left) / rect.width
    const ry = (e.clientY - rect.top) / rect.height
    const x = Math.floor(rx * mundo.ancho)
    const y = Math.floor(ry * mundo.alto)
    if (x < 0 || x >= mundo.ancho || y < 0 || y >= mundo.alto) {
      setHoverTexto(null)
      return
    }
    const agenteCerca = agentes.find(
      (a) => Math.abs(a.x - x) <= 1 && Math.abs(a.y - y) <= 1,
    )
    if (agenteCerca) {
      const pct =
        agenteCerca.capacidad > 0
          ? Math.round((agenteCerca.carga / agenteCerca.capacidad) * 100)
          : 0
      setHoverTexto(
        `${agenteCerca.id} (${agenteCerca.tipo === 'COSECHADORA' ? 'Cosechadora' : 'Carro'}) · ${etiquetaEstadoAgente(agenteCerca.estado)} · Carga ${Math.round(agenteCerca.carga)}/${agenteCerca.capacidad} (${pct}%)`,
      )
      return
    }
    const clave = `${x},${y}`
    if (x === mundo.bodega[0] && y === mundo.bodega[1]) {
      setHoverTexto(`Celda (${x}, ${y}) · Bodega`)
    } else if (sets.obstaculos.has(clave)) {
      setHoverTexto(`Celda (${x}, ${y}) · Obstáculo`)
    } else if (sets.caminos.has(clave)) {
      setHoverTexto(`Celda (${x}, ${y}) · Camino`)
    } else if (sets.fuera.has(clave)) {
      setHoverTexto(`Celda (${x}, ${y}) · Fuera de campo`)
    } else {
      setHoverTexto(`Celda (${x}, ${y})`)
    }
  }

  return (
    <div className="space-y-2.5">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex flex-wrap items-center gap-3 text-muted-foreground">
          <span className="inline-flex items-center gap-1.5">
            <span className="size-2.5 rounded-xs bg-[#d9e3a8] ring-1 ring-border" />
            Por cosechar
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="size-2.5 rounded-xs bg-[#c4a984] ring-1 ring-border" />
            Cosechado
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="size-2.5 rounded-xs bg-[#a8a29e]" />
            Camino
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="size-2.5 rounded-xs bg-[#b45309]" />
            Bodega
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="size-2.5 rounded-full bg-[#3f6212]" />
            Cosechadora
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="size-2.5 rounded-full bg-[#0369a1]" />
            Carro tolva
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="size-2.5 rounded-full ring-2 ring-[#f59e0b]" />
            Carga
          </span>
        </div>
        <span className="font-mono text-muted-foreground">
          {hoverTexto ?? `${mundo.ancho} × ${mundo.alto} celdas`}
        </span>
      </div>

      <div className="flex items-center justify-center overflow-hidden rounded-lg border bg-stone-100/70 p-2 dark:bg-stone-900/60">
        <canvas
          ref={canvasRef}
          onMouseMove={onMouseMove}
          onMouseLeave={() => setHoverTexto(null)}
          className="block w-full cursor-crosshair rounded-sm object-contain"
          style={{ maxHeight: alturaMax }}
          aria-label="Mapa del campo agrícola"
        />
      </div>
    </div>
  )
}
