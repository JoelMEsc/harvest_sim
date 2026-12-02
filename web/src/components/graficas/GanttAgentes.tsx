import { useMemo } from 'react'
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from '@/components/ui/tooltip'
import { Badge } from '@/components/ui/badge'
import { formatoEntero } from '@/lib/formato'
import {
  colorEstadoAgente,
  etiquetaEstadoAgente,
} from '@/lib/estadosAgente'
import type { AgenteResumen } from '@/types/datos'

interface PropsGanttAgentes {
  agentes: AgenteResumen[]
  ticksTotales?: number
}

export function GanttAgentes({ agentes, ticksTotales }: PropsGanttAgentes) {
  const maxTick = useMemo(() => {
    let max = ticksTotales ?? 0
    for (const a of agentes) {
      for (const t of a.tramos) {
        if (t.fin > max) max = t.fin
      }
    }
    return Math.max(1, max)
  }, [agentes, ticksTotales])

  const estadosPresentes = useMemo(() => {
    const set = new Set<string>()
    for (const a of agentes) {
      for (const t of a.tramos) set.add(t.estado)
    }
    return Array.from(set)
  }, [agentes])

  if (agentes.length === 0) {
    return (
      <div className="rounded-lg border border-dashed p-8 text-center text-sm text-muted-foreground">
        No hay tramos de actividad registrados para los agentes.
      </div>
    )
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3 text-xs">
        {estadosPresentes.map((est) => (
          <div key={est} className="flex items-center gap-1.5">
            <span
              className="size-2.5 rounded-xs"
              style={{ backgroundColor: colorEstadoAgente(est) }}
            />
            <span className="text-muted-foreground">
              {etiquetaEstadoAgente(est)}
            </span>
          </div>
        ))}
      </div>

      <div className="space-y-2.5">
        {agentes.map((agente) => (
          <div
            key={agente.id}
            className="grid grid-cols-[120px_1fr] items-center gap-3"
          >
            <div className="flex items-center gap-2">
              <span className="font-mono text-xs font-semibold">{agente.id}</span>
              <Badge
                variant="outline"
                className="px-1.5 py-0 text-[10px] font-normal"
              >
                {agente.tipo === 'COSECHADORA' ? 'Cosech.' : 'Carro'}
              </Badge>
            </div>
            <div className="relative h-7 w-full overflow-hidden rounded-md bg-muted/60">
              {agente.tramos.map((tramo, idx) => {
                const izq = (tramo.inicio / maxTick) * 100
                const ancho = Math.max(0.35, ((tramo.fin - tramo.inicio) / maxTick) * 100)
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
                        Ticks {formatoEntero(tramo.inicio)} – {formatoEntero(tramo.fin)} (
                        {formatoEntero(tramo.fin - tramo.inicio)} ticks)
                      </p>
                    </TooltipContent>
                  </Tooltip>
                )
              })}
            </div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-[120px_1fr] gap-3 text-[11px] text-muted-foreground">
        <span />
        <div className="flex justify-between font-mono">
          <span>0</span>
          <span>{formatoEntero(Math.round(maxTick * 0.25))}</span>
          <span>{formatoEntero(Math.round(maxTick * 0.5))}</span>
          <span>{formatoEntero(Math.round(maxTick * 0.75))}</span>
          <span>{formatoEntero(maxTick)} ticks</span>
        </div>
      </div>
    </div>
  )
}
