import { useEffect, useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Pause, Play, RotateCcw } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Slider } from '@/components/ui/slider'
import { Skeleton } from '@/components/ui/skeleton'
import {
  ToggleGroup,
  ToggleGroupItem,
} from '@/components/ui/toggle-group'
import { MapaCampo, type AgenteMapa } from '@/components/mapa/MapaCampo'
import { EstadoVacio } from '@/components/comun/EstadoVacio'
import { obtenerReplay } from '@/lib/firestore'
import {
  formatoDuracionHM,
  formatoEntero,
  formatoRelojCampo,
} from '@/lib/formato'

interface PropsReproductorReplay {
  corridaId: string
  replayTrozos: number
  segundosPorTick: number | null
}

const VELOCIDADES = [1, 2, 4, 8, 16, 32]
const LARGO_ESTELA = 15

export function ReproductorReplay({
  corridaId,
  replayTrozos,
  segundosPorTick,
}: PropsReproductorReplay) {
  const { data: replay, isLoading, error } = useQuery({
    queryKey: ['replay', corridaId],
    queryFn: () => obtenerReplay(corridaId),
    enabled: replayTrozos > 0,
  })

  const [indice, setIndice] = useState(0)
  const [reproduciendo, setReproduciendo] = useState(false)
  const [velocidad, setVelocidad] = useState(4)

  const totalCuadros = replay?.cuadros.length ?? 0
  const esReal = segundosPorTick != null && segundosPorTick > 0

  useEffect(() => {
    if (!reproduciendo || totalCuadros === 0) return
    const ms = Math.max(25, Math.round(480 / velocidad))
    const id = window.setInterval(() => {
      setIndice((prev) => {
        if (prev + 1 >= totalCuadros) {
          setReproduciendo(false)
          return prev
        }
        return prev + 1
      })
    }, ms)
    return () => window.clearInterval(id)
  }, [reproduciendo, velocidad, totalCuadros])

  // Acumula las celdas cosechadas hasta el cuadro `indice`
  const celdasAcumuladas = useMemo<[number, number][]>(() => {
    if (!replay || totalCuadros === 0) return []
    const limite = Math.min(indice, totalCuadros - 1)
    const acc: [number, number][] = []
    for (let i = 0; i <= limite; i++) {
      const cuadro = replay.cuadros[i]
      if (cuadro?.c) {
        for (const celda of cuadro.c) acc.push(celda)
      }
    }
    return acc
  }, [replay, indice, totalCuadros])

  const agentesActuales = useMemo<AgenteMapa[]>(() => {
    if (!replay || totalCuadros === 0) return []
    const cuadro = replay.cuadros[Math.min(indice, totalCuadros - 1)]
    if (!cuadro) return []
    return replay.agentes.map((meta, idx) => {
      const tuple = cuadro.a[idx] ?? [0, 0, 0, 0]
      return {
        id: meta.id,
        tipo: meta.tipo,
        capacidad: meta.capacidad,
        x: tuple[0],
        y: tuple[1],
        estado: replay.estados[tuple[2]] ?? '?',
        carga: tuple[3],
      }
    })
  }, [replay, indice, totalCuadros])

  // Estelas de las últimas ~15 posiciones por agente para orientación y rastro
  const estelas = useMemo<Record<string, [number, number][]>>(() => {
    if (!replay || totalCuadros === 0) return {}
    const fin = Math.min(indice, totalCuadros - 1)
    const inicio = Math.max(0, fin - (LARGO_ESTELA - 1))
    const mapa: Record<string, [number, number][]> = {}
    replay.agentes.forEach((meta, idx) => {
      const pts: [number, number][] = []
      for (let i = inicio; i <= fin; i++) {
        const tuple = replay.cuadros[i]?.a[idx]
        if (tuple && tuple[0] >= 0 && tuple[1] >= 0) {
          pts.push([tuple[0], tuple[1]])
        }
      }
      mapa[meta.id] = pts
    })
    return mapa
  }, [replay, indice, totalCuadros])

  if (replayTrozos <= 0) {
    return (
      <EstadoVacio
        titulo="Esta corrida no incluye replay cuadro por cuadro"
        descripcion="Para grabar y publicar el replay en Firestore ejecuta el publicador con la opción de replay habilitada."
        comando="python tools/publicar_firestore.py --todo"
      />
    )
  }

  if (isLoading) {
    return <Skeleton className="h-[460px] w-full rounded-xl" />
  }

  if (error || !replay || totalCuadros === 0) {
    return (
      <EstadoVacio
        titulo="No se pudo cargar el replay"
        descripcion={
          error instanceof Error
            ? error.message
            : 'No se encontraron cuadros en la subcolección replay.'
        }
      />
    )
  }

  const cuadroActual = replay.cuadros[Math.min(indice, totalCuadros - 1)]
  const tickActual = cuadroActual?.t ?? 0
  const tickFinal = replay.cuadros[totalCuadros - 1]?.t ?? tickActual

  return (
    <div className="space-y-4">
      <MapaCampo
        mundo={replay.mundo}
        celdasCosechadas={celdasAcumuladas}
        agentes={agentesActuales}
        estelas={estelas}
        esReal={esReal}
      />

      <div className="flex flex-col gap-3 rounded-lg border bg-card p-3.5 sm:flex-row sm:items-center">
        <div className="flex items-center gap-2">
          <Button
            size="icon"
            variant="default"
            onClick={() => {
              if (indice >= totalCuadros - 1) setIndice(0)
              setReproduciendo((r) => !r)
            }}
            aria-label={reproduciendo ? 'Pausar replay' : 'Reproducir replay'}
          >
            {reproduciendo ? (
              <Pause className="size-4" />
            ) : (
              <Play className="size-4" />
            )}
          </Button>
          <Button
            size="icon"
            variant="outline"
            onClick={() => {
              setReproduciendo(false)
              setIndice(0)
            }}
            aria-label="Reiniciar replay"
          >
            <RotateCcw className="size-4" />
          </Button>
        </div>

        <div className="flex flex-1 flex-col gap-1.5 px-1">
          <Slider
            value={[indice]}
            min={0}
            max={Math.max(0, totalCuadros - 1)}
            step={1}
            onValueChange={([v]) => {
              setReproduciendo(false)
              setIndice(v ?? 0)
            }}
            aria-label="Línea de tiempo del replay"
          />
          <div className="flex flex-wrap justify-between gap-2 font-mono text-[11px] text-muted-foreground">
            <span>
              Tick {formatoEntero(tickActual)} / {formatoEntero(tickFinal)}
              {esReal
                ? ` · ${formatoRelojCampo(tickActual * segundosPorTick)} (${formatoDuracionHM(tickActual * segundosPorTick)} / ${formatoDuracionHM(tickFinal * segundosPorTick)})`
                : ''}
            </span>
            <span>
              Cuadro {indice + 1} / {totalCuadros} (paso {replay.paso} ticks)
            </span>
          </div>
        </div>

        <ToggleGroup
          type="single"
          value={String(velocidad)}
          onValueChange={(val) => {
            if (val) setVelocidad(Number(val))
          }}
          variant="outline"
          size="sm"
          aria-label="Velocidad de reproducción"
        >
          {VELOCIDADES.map((v) => (
            <ToggleGroupItem key={v} value={String(v)} className="px-2 text-xs">
              {v}×
            </ToggleGroupItem>
          ))}
        </ToggleGroup>
      </div>
    </div>
  )
}
