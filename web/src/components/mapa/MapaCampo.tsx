import { useEffect, useMemo, useRef, useState } from 'react'
import { etiquetaEstadoAgente } from '@/lib/estadosAgente'
import { formatoGrano } from '@/lib/formato'
import { useTema } from '@/hooks/useTema'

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
  orientacion?: number
  estado: string
  carga: number
}

interface PropsMapaCampo {
  mundo: MundoMapa
  celdasCosechadas: [number, number][]
  agentes: AgenteMapa[]
  /** Últimas ~15 posiciones [x, y] por agente (si se omite, se acumula internamente para modo En vivo). */
  estelas?: Record<string, [number, number][]>
  /** Si la corrida está en escala real (kg → t). */
  esReal?: boolean
  alturaMax?: number
}

const LARGO_ESTELA = 15

/** Nombre corto para el mapa: cosechadora_1 → Cos1, carro_2 → Car2; cualquier otro id queda igual. */
function idCorto(id: string): string {
  const m = /^(cosechadora|carro)_(\d+)$/.exec(id)
  if (!m) return id
  return (m[1] === 'cosechadora' ? 'Cos' : 'Car') + m[2]
}

function dibujarEtiquetaPildora(
  ctx: CanvasRenderingContext2D,
  texto: string,
  cx: number,
  cy: number,
  bg: string,
  fg: string,
  fontSize = 10,
) {
  ctx.save()
  ctx.font = `700 ${fontSize}px ui-monospace, SFMono-Regular, Menlo, monospace`
  const m = ctx.measureText(texto)
  const padX = 4.5
  const h = fontSize + 5
  const w = m.width + padX * 2
  const x = cx - w / 2
  const y = cy - h / 2
  const r = 3.5

  ctx.beginPath()
  ctx.roundRect(x, y, w, h, r)
  ctx.fillStyle = bg
  ctx.fill()

  ctx.fillStyle = fg
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.fillText(texto, cx, cy + 0.5)
  ctx.restore()
}

function calcularAngulo(
  agente: AgenteMapa,
  estela: [number, number][] | undefined,
): number {
  if (estela && estela.length >= 2) {
    for (let i = estela.length - 2; i >= 0; i--) {
      const [px, py] = estela[i]
      if (px < 0 || py < 0) continue
      const dx = agente.x - px
      const dy = agente.y - py
      if (Math.abs(dx) > 1e-4 || Math.abs(dy) > 1e-4) {
        return Math.atan2(dy, dx)
      }
    }
  }
  if (typeof agente.orientacion === 'number' && Number.isFinite(agente.orientacion)) {
    return agente.orientacion
  }
  return 0
}

export function MapaCampo({
  mundo,
  celdasCosechadas,
  agentes,
  estelas,
  esReal = false,
  alturaMax = 560,
}: PropsMapaCampo) {
  const { temaEfectivo } = useTema()
  const esOscuro = temaEfectivo === 'oscuro'

  const contenedorRef = useRef<HTMLDivElement | null>(null)
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const [anchoContenedor, setAnchoContenedor] = useState(760)
  const [hoverTexto, setHoverTexto] = useState<string | null>(null)
  const [hoverAgenteId, setHoverAgenteId] = useState<string | null>(null)

  // Historial interno para modo EnVivo (cuando no se pasan `estelas` explícitas)
  const historialRef = useRef<Record<string, [number, number][]>>({})
  const posicionesRenderRef = useRef<
    { agente: AgenteMapa; cx: number; cy: number; radio: number }[]
  >([])

  useEffect(() => {
    const el = contenedorRef.current
    if (!el) return
    const medir = () => {
      const w = el.clientWidth
      if (w > 0) setAnchoContenedor(w)
    }
    medir()
    const observer = new ResizeObserver(medir)
    observer.observe(el)
    return () => observer.disconnect()
  }, [])

  // Reiniciar historial interno si cambia el mundo
  useEffect(() => {
    historialRef.current = {}
  }, [mundo])

  const sets = useMemo(() => {
    const obstaculos = new Set(mundo.obstaculos.map(([x, y]) => `${x},${y}`))
    const fuera = new Set(mundo.fuera_de_campo.map(([x, y]) => `${x},${y}`))
    const caminos = new Set(mundo.caminos.map(([x, y]) => `${x},${y}`))
    return { obstaculos, fuera, caminos }
  }, [mundo])

  // Paleta adaptable a tema claro y oscuro
  const paleta = useMemo(
    () =>
      esOscuro
        ? {
            cultivo: '#4c6629',
            fuera: '#272523',
            cosechado: '#5e4c38',
            camino: '#6b6763',
            obstaculo: '#171514',
            cuadricula: 'rgba(255, 255, 255, 0.06)',
            cosechadora: '#22c55e',
            cosechadoraEstela: 'rgba(34, 197, 94,',
            carro: '#38bdf8',
            carroEstela: 'rgba(56, 189, 248,',
            anilloFondo: 'rgba(15, 23, 42, 0.55)',
            anilloCarga: '#fbbf24',
            bordeVehiculo: '#0f172a',
            etiquetaBg: 'rgba(15, 23, 42, 0.88)',
            etiquetaFg: '#f8fafc',
            baseBorde: '#a8a29e',
            baseBg: 'rgba(28, 25, 23, 0.72)',
          }
        : {
            cultivo: '#dbe7a8',
            fuera: '#eceae6',
            cosechado: '#c7ac85',
            camino: '#a8a29e',
            obstaculo: '#44403c',
            cuadricula: 'rgba(41, 37, 36, 0.08)',
            cosechadora: '#15803d',
            cosechadoraEstela: 'rgba(21, 128, 61,',
            carro: '#0284c7',
            carroEstela: 'rgba(2, 132, 199,',
            anilloFondo: 'rgba(255, 255, 255, 0.65)',
            anilloCarga: '#f59e0b',
            bordeVehiculo: '#ffffff',
            etiquetaBg: 'rgba(15, 23, 42, 0.84)',
            etiquetaFg: '#ffffff',
            baseBorde: '#57534e',
            baseBg: 'rgba(255, 255, 255, 0.78)',
          },
    [esOscuro],
  )

  // Dimensiones CSS exactas manteniendo proporción dentro del ancho y altura máxima
  const dimensiones = useMemo(() => {
    if (mundo.ancho <= 0 || mundo.alto <= 0) {
      return { cssW: 320, cssH: 200, cellPx: 8 }
    }
    const maxW = Math.max(240, anchoContenedor - 16)
    let cssW = maxW
    let cssH = (cssW * mundo.alto) / mundo.ancho
    if (cssH > alturaMax) {
      cssH = alturaMax
      cssW = (cssH * mundo.ancho) / mundo.alto
    }
    const cellPx = cssW / mundo.ancho
    return { cssW, cssH, cellPx }
  }, [mundo.ancho, mundo.alto, anchoContenedor, alturaMax])

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas || mundo.ancho <= 0 || mundo.alto <= 0) return
    const ctx = canvas.getContext('2d')
    if (!ctx) return

    // Actualizar historial interno si no vienen estelas desde props
    if (!estelas) {
      const hist = historialRef.current
      for (const a of agentes) {
        if (a.x < 0 || a.y < 0) continue
        const arr = hist[a.id] ?? []
        const ultimo = arr[arr.length - 1]
        if (!ultimo || ultimo[0] !== a.x || ultimo[1] !== a.y) {
          const next: [number, number][] = [...arr, [a.x, a.y]]
          hist[a.id] =
            next.length > LARGO_ESTELA
              ? next.slice(next.length - LARGO_ESTELA)
              : next
        }
      }
    }
    const estelasActivas = estelas ?? historialRef.current

    const { cssW, cssH, cellPx } = dimensiones
    const dpr = Math.min(window.devicePixelRatio || 1, 3)

    canvas.width = Math.max(1, Math.round(cssW * dpr))
    canvas.height = Math.max(1, Math.round(cssH * dpr))
    canvas.style.width = `${cssW}px`
    canvas.style.height = `${cssH}px`

    ctx.setTransform(dpr, 0, 0, dpr, 0, 0)

    // 1. Fondo: cultivo de maíz por cosechar
    ctx.fillStyle = paleta.cultivo
    ctx.fillRect(0, 0, cssW, cssH)

    // 2. Fuera de campo
    ctx.fillStyle = paleta.fuera
    for (const [x, y] of mundo.fuera_de_campo) {
      ctx.fillRect(x * cellPx, y * cellPx, cellPx + 0.4, cellPx + 0.4)
    }

    // 3. Celdas ya cosechadas (rastrojo)
    ctx.fillStyle = paleta.cosechado
    for (const [x, y] of celdasCosechadas) {
      ctx.fillRect(x * cellPx, y * cellPx, cellPx + 0.4, cellPx + 0.4)
    }

    // 4. Caminos
    ctx.fillStyle = paleta.camino
    for (const [x, y] of mundo.caminos) {
      ctx.fillRect(x * cellPx, y * cellPx, cellPx + 0.4, cellPx + 0.4)
    }

    // 5. Obstáculos
    ctx.fillStyle = paleta.obstaculo
    for (const [x, y] of mundo.obstaculos) {
      ctx.fillRect(x * cellPx, y * cellPx, cellPx + 0.4, cellPx + 0.4)
    }

    // 6. Cuadrícula sutil si las celdas tienen buen tamaño
    if (cellPx >= 7) {
      ctx.strokeStyle = paleta.cuadricula
      ctx.lineWidth = 0.6
      ctx.beginPath()
      for (let x = 0; x <= mundo.ancho; x++) {
        const px = Math.round(x * cellPx) + 0.5
        ctx.moveTo(px, 0)
        ctx.lineTo(px, cssH)
      }
      for (let y = 0; y <= mundo.alto; y++) {
        const py = Math.round(y * cellPx) + 0.5
        ctx.moveTo(0, py)
        ctx.lineTo(cssW, py)
      }
      ctx.stroke()
    }

    // 7. Bases de agentes (agrupadas por celda para no encimar etiquetas)
    const basesPorCelda = new Map<string, { x: number; y: number; ids: string[] }>()
    for (const [id, [bx, by]] of Object.entries(mundo.bases)) {
      const key = `${bx},${by}`
      const prev = basesPorCelda.get(key)
      if (prev) {
        prev.ids.push(id)
      } else {
        basesPorCelda.set(key, { x: bx, y: by, ids: [id] })
      }
    }
    for (const base of basesPorCelda.values()) {
      const cx = (base.x + 0.5) * cellPx
      const cy = (base.y + 0.5) * cellPx
      const s = Math.max(12, Math.min(18, cellPx * 1.15))

      ctx.save()
      ctx.fillStyle = paleta.baseBg
      ctx.strokeStyle = paleta.baseBorde
      ctx.lineWidth = 1.5
      ctx.setLineDash([3, 2])
      ctx.beginPath()
      ctx.roundRect(cx - s / 2, cy - s / 2, s, s, 3)
      ctx.fill()
      ctx.stroke()
      ctx.setLineDash([])

      // Ícono de bandera/techo simple
      ctx.fillStyle = paleta.baseBorde
      ctx.font = '700 9px sans-serif'
      ctx.textAlign = 'center'
      ctx.textBaseline = 'middle'
      ctx.fillText('B', cx, cy + 0.5)
      ctx.restore()

      const textoBase =
        base.ids.length === 1 ? `Base ${idCorto(base.ids[0])}` : `Bases (${base.ids.length})`
      const labelY = cy + s / 2 + 9 > cssH - 8 ? cy - s / 2 - 9 : cy + s / 2 + 9
      dibujarEtiquetaPildora(
        ctx,
        textoBase,
        Math.min(cssW - 28, Math.max(28, cx)),
        labelY,
        esOscuro ? 'rgba(68, 64, 60, 0.88)' : 'rgba(87, 83, 78, 0.85)',
        '#fafaf9',
        9,
      )
    }

    // 8. Bodega (ícono de granero/silo con techo + etiqueta)
    const [box, boy] = mundo.bodega
    {
      const cx = (box + 0.5) * cellPx
      const cy = (boy + 0.5) * cellPx
      const sz = Math.max(18, Math.min(26, cellPx * 1.7))
      const half = sz / 2

      ctx.save()
      // Sombra ligera
      ctx.fillStyle = 'rgba(0, 0, 0, 0.22)'
      ctx.beginPath()
      ctx.roundRect(cx - half + 1.5, cy - half + 2, sz, sz, 4)
      ctx.fill()

      // Cuerpo del granero
      ctx.fillStyle = '#b45309'
      ctx.strokeStyle = '#fef3c7'
      ctx.lineWidth = 1.8
      ctx.beginPath()
      ctx.moveTo(cx, cy - half) // cúspide del techo
      ctx.lineTo(cx + half, cy - half * 0.15)
      ctx.lineTo(cx + half * 0.85, cy - half * 0.15)
      ctx.lineTo(cx + half * 0.85, cy + half)
      ctx.lineTo(cx - half * 0.85, cy + half)
      ctx.lineTo(cx - half * 0.85, cy - half * 0.15)
      ctx.lineTo(cx - half, cy - half * 0.15)
      ctx.closePath()
      ctx.fill()
      ctx.stroke()

      // Puerta del granero
      ctx.fillStyle = '#fef3c7'
      ctx.fillRect(cx - sz * 0.16, cy + half * 0.2, sz * 0.32, half * 0.78)
      ctx.restore()

      const labelY = cy - half - 10 < 10 ? cy + half + 10 : cy - half - 10
      dibujarEtiquetaPildora(
        ctx,
        'Bodega',
        Math.min(cssW - 26, Math.max(26, cx)),
        labelY,
        'rgba(180, 83, 9, 0.94)',
        '#fffbeb',
        9.5,
      )
    }

    // 9. Estelas cortas (últimas ~15 posiciones por agente)
    for (const a of agentes) {
      const puntos = (estelasActivas[a.id] ?? []).filter(
        ([x, y]) => x >= 0 && y >= 0,
      )
      if (puntos.length < 2) continue
      const colorBase =
        a.tipo === 'COSECHADORA'
          ? paleta.cosechadoraEstela
          : paleta.carroEstela

      ctx.save()
      ctx.lineCap = 'round'
      ctx.lineJoin = 'round'
      for (let i = 1; i < puntos.length; i++) {
        const [x0, y0] = puntos[i - 1]
        const [x1, y1] = puntos[i]
        // Evitar líneas artificiales ante teletransportes o saltos enormes
        if (Math.hypot(x1 - x0, y1 - y0) > Math.max(mundo.ancho, mundo.alto) * 0.4) {
          continue
        }
        const frac = i / (puntos.length - 1)
        const alpha = 0.08 + frac * 0.48
        ctx.strokeStyle = `${colorBase} ${alpha.toFixed(2)})`
        ctx.lineWidth = 1.4 + frac * 2.2
        ctx.beginPath()
        ctx.moveTo((x0 + 0.5) * cellPx, (y0 + 0.5) * cellPx)
        ctx.lineTo((x1 + 0.5) * cellPx, (y1 + 0.5) * cellPx)
        ctx.stroke()
      }
      ctx.restore()
    }

    // 10. Agentes: separar si comparten celda (p. ej. en bodega) y dibujar ícono orientado ≥ 10 px + anillo de carga
    const radioBase = Math.max(10, Math.min(16, cellPx * 0.85))
    const agentesValidos = agentes.filter((a) => a.x >= 0 && a.y >= 0)

    const gruposCelda = new Map<string, AgenteMapa[]>()
    for (const a of agentesValidos) {
      const clave = `${Math.round(a.x)},${Math.round(a.y)}`
      const arr = gruposCelda.get(clave)
      if (arr) arr.push(a)
      else gruposCelda.set(clave, [a])
    }

    const posicionesRender: {
      agente: AgenteMapa
      cx: number
      cy: number
      radio: number
    }[] = []

    for (const grupo of gruposCelda.values()) {
      const n = grupo.length
      grupo.forEach((a, idx) => {
        let cx = (a.x + 0.5) * cellPx
        let cy = (a.y + 0.5) * cellPx
        if (n > 1) {
          const anguloOffset = (idx * Math.PI * 2) / n - Math.PI / 4
          const distOffset = radioBase * 0.92
          cx += Math.cos(anguloOffset) * distOffset
          cy += Math.sin(anguloOffset) * distOffset
        }
        // Mantener dentro del lienzo con margen para el anillo
        const margen = radioBase + 4
        cx = Math.max(margen, Math.min(cssW - margen, cx))
        cy = Math.max(margen, Math.min(cssH - margen, cy))
        posicionesRender.push({ agente: a, cx, cy, radio: radioBase })
      })
    }
    posicionesRenderRef.current = posicionesRender

    const mostrarTodasEtiquetas = agentesValidos.length <= 8
    // Si dos vehículos quedan casi encima (p. ej. todos en su base al inicio), sus etiquetas se enciman:
    // esas solo se ven al pasar el ratón.
    const encimado = (i: number) => {
      const p = posicionesRender[i]
      return posicionesRender.some(
        (q, j) => j !== i && Math.hypot(q.cx - p.cx, q.cy - p.cy) < (p.radio + q.radio) * 3.5,
      )
    }

    posicionesRender.forEach(({ agente: a, cx, cy, radio }, indice) => {
      const pctCarga =
        a.capacidad > 0 ? Math.max(0, Math.min(1, a.carga / a.capacidad)) : 0
      const estUpper = a.estado.toUpperCase()
      const esperando =
        estUpper.includes('ESPERA') ||
        estUpper.includes('LLENA') ||
        estUpper.includes('BLOQ')
      const esHover = hoverAgenteId === a.id
      const colorTipo =
        a.tipo === 'COSECHADORA' ? paleta.cosechadora : paleta.carro
      const theta = calcularAngulo(a, estelasActivas[a.id])

      ctx.save()

      // Halo rojo si espera / llena / bloqueado
      if (esperando) {
        ctx.beginPath()
        ctx.arc(cx, cy, radio + 5, 0, Math.PI * 2)
        ctx.fillStyle = 'rgba(220, 38, 38, 0.30)'
        ctx.fill()
      }

      // Disco base suave detrás del ícono para contraste
      ctx.beginPath()
      ctx.arc(cx, cy, radio + 1.5, 0, Math.PI * 2)
      ctx.fillStyle = esOscuro
        ? 'rgba(15, 23, 42, 0.72)'
        : 'rgba(255, 255, 255, 0.88)'
      ctx.fill()

      // Pista del anillo de carga
      ctx.beginPath()
      ctx.arc(cx, cy, radio + 2.2, 0, Math.PI * 2)
      ctx.strokeStyle = paleta.anilloFondo
      ctx.lineWidth = 2.6
      ctx.stroke()

      // Arco de carga (lleno proporcional a carga/capacidad)
      if (pctCarga > 0.01) {
        ctx.beginPath()
        ctx.arc(
          cx,
          cy,
          radio + 2.2,
          -Math.PI / 2,
          -Math.PI / 2 + Math.PI * 2 * pctCarga,
        )
        ctx.strokeStyle = pctCarga >= 0.98 ? '#ef4444' : paleta.anilloCarga
        ctx.lineWidth = 3
        ctx.lineCap = 'round'
        ctx.stroke()
      }

      // Flecha / triángulo orientado hacia la dirección de movimiento
      ctx.translate(cx, cy)
      ctx.rotate(theta)

      const tip = radio * 0.92
      const back = -radio * 0.72
      const wing = radio * 0.68
      const notch = -radio * 0.34

      ctx.beginPath()
      ctx.moveTo(tip, 0)
      ctx.lineTo(back, -wing)
      ctx.lineTo(notch, 0)
      ctx.lineTo(back, wing)
      ctx.closePath()

      ctx.fillStyle = colorTipo
      ctx.fill()
      ctx.strokeStyle = paleta.bordeVehiculo
      ctx.lineWidth = esHover ? 2 : 1.4
      ctx.lineJoin = 'round'
      ctx.stroke()

      ctx.restore()

      // Etiqueta corta (C1, C2, K1, K2...) siempre si hay pocos o al pasar el ratón
      if ((mostrarTodasEtiquetas && !encimado(indice)) || esHover) {
        const yEtiq = cy - radio - 10 < 10 ? cy + radio + 10 : cy - radio - 10
        dibujarEtiquetaPildora(
          ctx,
          idCorto(a.id),
          Math.min(cssW - 18, Math.max(18, cx)),
          yEtiq,
          esHover ? colorTipo : paleta.etiquetaBg,
          paleta.etiquetaFg,
          esHover ? 10.5 : 9.5,
        )
      }
    })
  }, [
    mundo,
    celdasCosechadas,
    agentes,
    estelas,
    dimensiones,
    paleta,
    esOscuro,
    hoverAgenteId,
  ])

  const onMouseMove = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const rect = e.currentTarget.getBoundingClientRect()
    const px = e.clientX - rect.left
    const py = e.clientY - rect.top

    // Buscar agente más cercano en coordenadas de pantalla (para capturar íconos grandes y desplazados)
    let agenteHit: AgenteMapa | null = null
    let mejorDist = Infinity
    for (const item of posicionesRenderRef.current) {
      const d = Math.hypot(px - item.cx, py - item.cy)
      if (d <= item.radio + 6 && d < mejorDist) {
        mejorDist = d
        agenteHit = item.agente
      }
    }

    if (agenteHit) {
      if (hoverAgenteId !== agenteHit.id) setHoverAgenteId(agenteHit.id)
      const pct =
        agenteHit.capacidad > 0
          ? Math.round((agenteHit.carga / agenteHit.capacidad) * 100)
          : 0
      const cargaTxt = `${formatoGrano(agenteHit.carga, esReal, true)} / ${formatoGrano(agenteHit.capacidad, esReal, true)}`
      setHoverTexto(
        `${agenteHit.id} (${agenteHit.tipo === 'COSECHADORA' ? 'Cosechadora' : 'Carro'}) · ${etiquetaEstadoAgente(agenteHit.estado)} · Carga ${cargaTxt} (${pct} %)`,
      )
      return
    }

    if (hoverAgenteId !== null) setHoverAgenteId(null)

    const rx = px / rect.width
    const ry = py / rect.height
    const x = Math.floor(rx * mundo.ancho)
    const y = Math.floor(ry * mundo.alto)
    if (x < 0 || x >= mundo.ancho || y < 0 || y >= mundo.alto) {
      setHoverTexto(null)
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
            <span
              className="size-2.5 rounded-xs ring-1 ring-border"
              style={{ backgroundColor: paleta.cultivo }}
            />
            Por cosechar
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span
              className="size-2.5 rounded-xs ring-1 ring-border"
              style={{ backgroundColor: paleta.cosechado }}
            />
            Cosechado
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span
              className="size-2.5 rounded-xs"
              style={{ backgroundColor: paleta.camino }}
            />
            Camino
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="size-2.5 rounded-xs bg-[#b45309]" />
            Bodega
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span
              className="size-2.5 rounded-full"
              style={{ backgroundColor: paleta.cosechadora }}
            />
            Cosechadora
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span
              className="size-2.5 rounded-full"
              style={{ backgroundColor: paleta.carro }}
            />
            Carro tolva
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span
              className="size-2.5 rounded-full border-2"
              style={{ borderColor: paleta.anilloCarga }}
            />
            Anillo de carga
          </span>
        </div>
        <span className="font-mono text-muted-foreground">
          {hoverTexto ?? `${mundo.ancho} × ${mundo.alto} celdas`}
        </span>
      </div>

      <div
        ref={contenedorRef}
        className="flex w-full items-center justify-center overflow-hidden rounded-lg border bg-stone-100/80 p-2 dark:bg-stone-900/70"
      >
        <canvas
          ref={canvasRef}
          onMouseMove={onMouseMove}
          onMouseLeave={() => {
            setHoverTexto(null)
            setHoverAgenteId(null)
          }}
          className="block cursor-crosshair rounded-sm"
          aria-label="Mapa del campo agrícola"
        />
      </div>
    </div>
  )
}
