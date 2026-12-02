import { useMemo } from 'react'
import { Tractor, Truck } from 'lucide-react'
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from '@/components/ui/tooltip'
import { Badge } from '@/components/ui/badge'
import { formatoDuracionHM, formatoEntero } from '@/lib/formato'
import {
  colorEstadoAgente,
  etiquetaEstadoAgente,
} from '@/lib/estadosAgente'
import type { AgenteResumen } from '@/types/datos'

interface PropsGanttAgentes {
  agentes: AgenteResumen[]
  ticksTotales?: number
  segundosPorTick?: number | null
}

const FRACCIONES_EJE = [0, 0.25, 0.5, 0.75, 1] as const

export function GanttAgentes({
  agentes,
  ticksTotales,
  segundosPorTick,
}: PropsGanttAgentes) {
  const maxTick = useMemo(() => {
    let max = ticksTotales ?? 0
    for (const a of agentes) {
      for (const t of a.tramos ?? []) {
        if (t.fin > max) max = t.fin
      }
    }
    return Math.max(1, max)
  }, [agentes, ticksTotales])

  const estadosPresentes = useMemo(() => {
    const set = new Set<string>()
    for (const a of agentes) {
      for (const t of a.tramos ?? []) set.add(t.estado)
    }
    return Array.from(set)
  }, [agentes])

  const tieneEscalaReal = segundosPorTick != null && segundosPorTick > 0

  if (agentes.length === 0) {
    return (
      <div className="rounded-lg border border-dashed p-8 text-center text-sm text-muted-foreground">
        No hay tramos de actividad registrados para los agentes.
      </div>
    )
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-xs">
        {estadosPresentes.map((est) => (
          <div key={est} className="flex items-center gap-1.5">
            <span
              className="size-2.5 shrink-0 rounded-xs ring-1 ring-black/15 dark:ring-white/20"
              style={{ backgroundColor: colorEstadoAgente(est) }}
            />
            <span className="text-foreground/85">
              {etiquetaEstadoAgente(est)}
            </span>
          </div>
        ))}
      </div>

      <div className="space-y-2.5">
        {agentes.map((agente) => {
          const esCosechadora = agente.tipo === 'COSECHADORA'
          return (
            <div
              key={agente.id}
              className="grid grid-cols-[152px_1fr] items-center gap-3 sm:grid-cols-[172px_1fr]"
            >
              <div className="flex min-w-0 items-center gap-2">
                <span className="shrink-0 font-mono text-xs font-semibold">
                  {agente.id}
                </span>
                <Badge
                  variant="outline"
                  className="inline-flex shrink-0 items-center gap-1 whitespace-nowrap px-1.5 py-0.5 text-[10px] font-medium"
                >
                  {esCosechadora ? (
                    <Tractor className="size-3 text-emerald-600 dark:text-emerald-400" />
                  ) : (
                    <Truck className="size-3 text-sky-600 dark:text-sky-400" />
                  )}
                  <span>{esCosechadora ? 'Cosechadora' : 'Carro'}</span>
                </Badge>
              </div>
              <div className="relative h-7 w-full overflow-hidden rounded-md bg-muted/70 ring-1 ring-border/60">
                {(agente.tramos ?? []).map((tramo, idx) => {
                  const izq = (tramo.inicio / maxTick) * 100
                  const ancho = Math.max(
                    0.35,
                    ((tramo.fin - tramo.inicio) / maxTick) * 100,
                  )
                  const durTicks = tramo.fin - tramo.inicio
                  return (
                    <Tooltip key={`${agente.id}-${idx}`}>
                      <TooltipTrigger asChild>
                        <div
                          className="absolute top-0 bottom-0 cursor-pointer border-r border-background/25 transition-opacity hover:opacity-85"
                          style={{
                            left: `${izq}%`,
                            width: `${ancho}%`,
                            backgroundColor: colorEstadoAgente(tramo.estado),
                          }}
                        />
                      </TooltipTrigger>
                      <TooltipContent>
                        <p className="font-medium">
                          {agente.id} · {etiquetaEstadoAgente(tramo.estado)}
                        </p>
                        <p className="text-xs opacity-90">
                          Ticks {formatoEntero(tramo.inicio)} –{' '}
                          {formatoEntero(tramo.fin)} ({formatoEntero(durTicks)}{' '}
                          ticks
                          {tieneEscalaReal
                            ? ` · ${formatoDuracionHM(durTicks * segundosPorTick)}`
                            : ''}
                          )
                        </p>
                      </TooltipContent>
                    </Tooltip>
                  )
                })}
              </div>
            </div>
          )
        })}
      </div>

      {/* Eje de tiempo: ticks + horas reales si existe segundos_por_tick */}
      <div className="grid grid-cols-[152px_1fr] gap-3 text-[11px] text-muted-foreground sm:grid-cols-[172px_1fr]">
        <span className="self-start text-right font-medium text-muted-foreground/80">
          {tieneEscalaReal ? 'Ticks / Horas' : 'Ticks'}
        </span>
        <div className="space-y-0.5 font-mono">
          <div className="flex justify-between">
            {FRACCIONES_EJE.map((f, i) => {
              const t = Math.round(maxTick * f)
              return (
                <span key={f}>
                  {formatoEntero(t)}
                  {i === FRACCIONES_EJE.length - 1 ? ' ticks' : ''}
                </span>
              )
            })}
          </div>
          {tieneEscalaReal && (
            <div className="flex justify-between text-[10px] text-muted-foreground/80">
              {FRACCIONES_EJE.map((f) => {
                const t = Math.round(maxTick * f)
                return (
                  <span key={f}>
                    {formatoDuracionHM(t * segundosPorTick)}
                  </span>
                )
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
