import { useMemo } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import { Plus, Trophy, X } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { Skeleton } from '@/components/ui/skeleton'
import { EstadoVacio } from '@/components/comun/EstadoVacio'
import { GraficaBarras } from '@/components/graficas/GraficaBarras'
import { GraficaRadar } from '@/components/graficas/GraficaRadar'
import { GraficaLineas } from '@/components/graficas/GraficaLineas'
import { listarCorridas, obtenerCorridasPorIds } from '@/lib/firestore'
import {
  esMenorMejor,
  etiquetaEstrategia,
  etiquetaMetrica,
  formatoValorMetrica,
  horasRealesCorrida,
} from '@/lib/formato'
import type { Corrida } from '@/types/datos'

const COLORES_COMPARACION = [
  'var(--chart-1)',
  'var(--chart-2)',
  'var(--chart-3)',
  'var(--chart-4)',
  'var(--chart-5)',
  '#7c3aed',
]

const METRICAS_CLAVE = [
  'tiempo_completacion',
  'porcentaje_ocioso',
  'tiempo_ocioso_total',
  'grano_total_entregado',
  'porcentaje_entregado',
  'utilizacion_carro',
  'eficiencia_campo',
  'ticks_bloqueados',
  'colisiones',
  'combustible_usado',
  'distancia_total',
  'horas',
  'toneladas_entregadas',
  'ha_por_hora',
  'ganancia_cosecha',
  'total_cosecha',
  'costo_total',
]

function leerMetricaCorrida(c: Corrida, clave: string): number | null {
  if (clave === 'horas') {
    return horasRealesCorrida(c)
  }
  if (clave === 'grano_total_entregado') {
    const v = c.metricas.grano_total_entregado ?? c.metricas.grano_entregado_total
    return typeof v === 'number' ? v : null
  }
  if (clave in c.metricas && typeof c.metricas[clave] === 'number') {
    return c.metricas[clave]
  }
  if (c.reales && clave in c.reales && typeof c.reales[clave] === 'number') {
    return c.reales[clave]
  }
  if (c.economia) {
    if (clave === 'ganancia_cosecha') return c.economia.ganancia_cosecha
    if (clave === 'total_cosecha') return c.economia.costos.total_cosecha
    if (clave === 'toneladas_entregadas') return c.economia.toneladas_entregadas
  }
  return null
}

function etiquetaCorta(c: Corrida): string {
  return `${etiquetaEstrategia(c.estrategia)} (s${c.seed})`
}

export function Comparar() {
  const [searchParams, setSearchParams] = useSearchParams()
  const { data: todas, isLoading } = useQuery({
    queryKey: ['corridas'],
    queryFn: listarCorridas,
  })

  const ids = useMemo(() => {
    const raw = searchParams.get('ids') ?? ''
    return raw
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean)
      .slice(0, 6)
  }, [searchParams])

  // las seleccionadas se bajan completas (con series) solo cuando se comparan
  const { data: completas } = useQuery({
    queryKey: ['corridas-completas', ids.join(',')],
    queryFn: () => obtenerCorridasPorIds(ids),
    enabled: ids.length > 0,
  })
  const seleccionadas = useMemo(() => {
    const map = new Map((completas ?? []).map((c) => [c.id, c]))
    return ids.map((id) => map.get(id)).filter((c): c is Corrida => Boolean(c))
  }, [completas, ids])

  const disponiblesParaAgregar = useMemo(
    () => (todas ?? []).filter((c) => !ids.includes(c.id)),
    [todas, ids],
  )

  const actualizarIds = (nuevos: string[]) => {
    if (nuevos.length === 0) {
      setSearchParams({})
    } else {
      setSearchParams({ ids: nuevos.join(',') })
    }
  }

  const agregarId = (id: string) => {
    if (!id || ids.includes(id) || ids.length >= 6) return
    actualizarIds([...ids, id])
  }

  const quitarId = (id: string) => {
    actualizarIds(ids.filter((x) => x !== id))
  }

  const filasMetricas = useMemo(() => {
    return METRICAS_CLAVE.map((clave) => {
      const valores = seleccionadas.map((c) => leerMetricaCorrida(c, clave))
      const presentes = valores.filter((v): v is number => v !== null)
      if (presentes.length === 0) return null
      const menorMejor = esMenorMejor(clave)
      const mejor = menorMejor ? Math.min(...presentes) : Math.max(...presentes)
      return { clave, valores, mejor, menorMejor }
    }).filter((f): f is NonNullable<typeof f> => f !== null)
  }, [seleccionadas])

  const datosBarras = useMemo(() => {
    const items: { clave: string; etiqueta: string; esFraccion?: boolean }[] = [
      { clave: 'porcentaje_ocioso', etiqueta: '% Ocioso' },
      { clave: 'utilizacion_carro', etiqueta: 'Uso de carros (%)', esFraccion: true },
      { clave: 'eficiencia_campo', etiqueta: 'Eficiencia campo (%)' },
      { clave: 'porcentaje_entregado', etiqueta: '% Entregado' },
    ]
    return items
      .map((item) => {
        const fila: Record<string, string | number> = {
          metrica: item.etiqueta,
        }
        let hayDatos = false
        seleccionadas.forEach((c, idx) => {
          const val = leerMetricaCorrida(c, item.clave)
          if (val !== null) {
            const pct = item.esFraccion ? val * 100 : val
            fila[`c${idx}`] = Number(pct.toFixed(1))
            hayDatos = true
          }
        })
        return hayDatos ? fila : null
      })
      .filter((x): x is Record<string, string | number> => x !== null)
  }, [seleccionadas])

  const datosRadar = useMemo(() => {
    if (seleccionadas.length < 2) return []
    const ejes = [
      { clave: 'tiempo_completacion', titulo: 'Velocidad' },
      { clave: 'porcentaje_ocioso', titulo: 'Bajo ocio' },
      { clave: 'utilizacion_carro', titulo: 'Uso carros' },
      { clave: 'porcentaje_entregado', titulo: 'Entrega' },
      { clave: 'combustible_usado', titulo: 'Eficiencia diésel' },
      { clave: 'ganancia_cosecha', titulo: 'Ganancia' },
    ]
    return ejes
      .map((eje) => {
        const vals = seleccionadas.map((c) => leerMetricaCorrida(c, eje.clave))
        const validos = vals.filter((v): v is number => v !== null)
        if (validos.length === 0) return null
        const min = Math.min(...validos)
        const max = Math.max(...validos)
        const menorMejor = esMenorMejor(eje.clave)

        const fila: Record<string, string | number> = { eje: eje.titulo }
        seleccionadas.forEach((_, idx) => {
          const v = vals[idx]
          if (v === null) {
            fila[`c${idx}`] = 0
          } else if (max === min) {
            fila[`c${idx}`] = 100
          } else {
            const norm = menorMejor
              ? (max - v) / (max - min)
              : (v - min) / (max - min)
            fila[`c${idx}`] = Math.round(20 + norm * 80)
          }
        })
        return fila
      })
      .filter((x): x is Record<string, string | number> => x !== null)
  }, [seleccionadas])

  const todasReales = useMemo(
    () =>
      seleccionadas.length > 0 &&
      seleccionadas.every((c) => (c.mundo?.segundos_por_tick ?? 0) > 0),
    [seleccionadas],
  )

  // Series superpuestas normalizadas por avance (0..100% de puntos) o ticks
  const seriesSuperpuestas = useMemo(() => {
    if (seleccionadas.length === 0) return { cosechado: [], ocioso: [] }
    const maxTick = Math.max(
      ...seleccionadas.map((c) => {
        const ticks = c.series?.tick ?? []
        return ticks[ticks.length - 1] ?? 0
      }),
    )
    if (maxTick <= 0) return { cosechado: [], ocioso: [] }
    const pasos = 60
    const cosechado: Record<string, number | null>[] = []
    const ocioso: Record<string, number | null>[] = []

    const buscarValor = (ticks: number[], vals: number[], t: number): number | null => {
      if (ticks.length === 0) return null
      if (t > ticks[ticks.length - 1]) return vals[vals.length - 1] ?? null
      let idx = 0
      while (idx < ticks.length - 1 && ticks[idx + 1] <= t) idx++
      return vals[idx] ?? null
    }

    for (let i = 0; i <= pasos; i++) {
      const t = Math.round((i / pasos) * maxTick)
      const fCos: Record<string, number | null> = { tick: t }
      const fOcio: Record<string, number | null> = { tick: t }
      seleccionadas.forEach((c, idx) => {
        const rawCos = buscarValor(
          c.series?.tick ?? [],
          c.series?.cosechado_acumulado ?? [],
          t,
        )
        fCos[`c${idx}`] =
          rawCos == null
            ? null
            : todasReales
              ? Number((rawCos / 1000).toFixed(2))
              : rawCos
        fOcio[`c${idx}`] = buscarValor(
          c.series?.tick ?? [],
          c.series?.ocioso_acumulado ?? [],
          t,
        )
      })
      cosechado.push(fCos)
      ocioso.push(fOcio)
    }

    return { cosechado, ocioso }
  }, [seleccionadas, todasReales])

  const seriesConfig = useMemo(
    () =>
      seleccionadas.map((c, idx) => ({
        clave: `c${idx}`,
        etiqueta: etiquetaCorta(c),
        color: COLORES_COMPARACION[idx % COLORES_COMPARACION.length],
      })),
    [seleccionadas],
  )

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h2 className="text-2xl font-bold tracking-tight">
            Comparar corridas
          </h2>
          <p className="text-sm text-muted-foreground">
            Contrasta de 2 a 6 corridas lado a lado con detección automática del
            mejor indicador.
          </p>
        </div>

        {disponiblesParaAgregar.length > 0 && ids.length < 6 && (
          <Select onValueChange={agregarId} value="">
            <SelectTrigger className="w-full sm:w-72" aria-label="Agregar corrida a la comparación">
              <div className="flex items-center gap-1.5 text-muted-foreground">
                <Plus className="size-3.5" />
                <SelectValue placeholder="Agregar corrida…" />
              </div>
            </SelectTrigger>
            <SelectContent>
              {disponiblesParaAgregar.map((c) => (
                <SelectItem key={c.id} value={c.id}>
                  {c.titulo || c.escenario} — {etiquetaEstrategia(c.estrategia)} (s
                  {c.seed})
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        )}
      </div>

      {/* Chips de corridas seleccionadas */}
      {seleccionadas.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {seleccionadas.map((c, idx) => (
            <Badge
              key={c.id}
              variant="secondary"
              className="gap-2 py-1 pr-1.5 pl-2.5 text-xs"
            >
              <span
                className="size-2.5 rounded-full"
                style={{
                  backgroundColor:
                    COLORES_COMPARACION[idx % COLORES_COMPARACION.length],
                }}
              />
              <Link
                to={`/corridas/${encodeURIComponent(c.id)}`}
                className="hover:underline"
              >
                {c.titulo || c.escenario} ({etiquetaEstrategia(c.estrategia)})
              </Link>
              <Button
                variant="ghost"
                size="icon"
                className="size-5 rounded-full"
                onClick={() => quitarId(c.id)}
                aria-label={`Quitar ${c.id}`}
              >
                <X className="size-3" />
              </Button>
            </Badge>
          ))}
        </div>
      )}

      {isLoading ? (
        <Skeleton className="h-72 w-full rounded-xl" />
      ) : seleccionadas.length === 0 ? (
        <EstadoVacio
          titulo="Selecciona corridas para comparar"
          descripcion="Usa el selector superior o marca de 2 a 6 corridas desde la tabla de Corridas para analizar sus métricas y curvas."
          accion={
            <Button asChild size="sm" variant="outline">
              <Link to="/corridas">Ir a Corridas</Link>
            </Button>
          }
        />
      ) : (
        <>
          {/* Tabla lado a lado */}
          <Card className="overflow-hidden">
            <CardHeader>
              <CardTitle className="text-base">
                Tabla comparativa de métricas clave
              </CardTitle>
              <CardDescription>
                El mejor valor de cada fila se resalta automáticamente según si
                menor o mayor es mejor.
              </CardDescription>
            </CardHeader>
            <CardContent className="overflow-x-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Métrica</TableHead>
                    <TableHead className="text-xs text-muted-foreground">
                      Criterio
                    </TableHead>
                    {seleccionadas.map((c) => (
                      <TableHead key={c.id} className="text-right">
                        <div className="font-semibold">{etiquetaCorta(c)}</div>
                        <div className="font-mono text-[10px] font-normal text-muted-foreground">
                          {c.escenario}
                        </div>
                      </TableHead>
                    ))}
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {filasMetricas.map((fila) => (
                    <TableRow key={fila.clave}>
                      <TableCell className="font-medium">
                        {etiquetaMetrica(fila.clave)}
                      </TableCell>
                      <TableCell className="text-xs text-muted-foreground">
                        {fila.menorMejor ? 'Menor mejor' : 'Mayor mejor'}
                      </TableCell>
                      {fila.valores.map((val, idx) => {
                        const esMejor =
                          val !== null &&
                          seleccionadas.length > 1 &&
                          Math.abs(val - fila.mejor) < 1e-9
                        return (
                          <TableCell
                            key={`${fila.clave}-${idx}`}
                            className={`text-right font-mono text-xs ${
                              esMejor
                                ? 'bg-emerald-500/10 font-semibold text-emerald-700 dark:text-emerald-300'
                                : ''
                            }`}
                          >
                            <span className="inline-flex items-center justify-end gap-1">
                              {esMejor && <Trophy className="size-3" />}
                              {formatoValorMetrica(fila.clave, val, {
                                segundosPorTick:
                                  seleccionadas[idx]?.mundo?.segundos_por_tick,
                              })}
                            </span>
                          </TableCell>
                        )
                      })}
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>

          {/* Barras agrupadas y Radar */}
          <div className="grid gap-5 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="text-base">
                  Indicadores porcentuales comparados (%)
                </CardTitle>
              </CardHeader>
              <CardContent>
                <GraficaBarras
                  datos={datosBarras}
                  claveCategoria="metrica"
                  series={seriesConfig}
                  altura={300}
                  formatoY={(v) => `${v}%`}
                />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-base">
                  Perfil normalizado (0–100, mayor = mejor)
                </CardTitle>
                <CardDescription>
                  Escala relativa entre las corridas seleccionadas.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <GraficaRadar
                  datos={datosRadar}
                  claveEje="eje"
                  series={seriesConfig}
                  altura={300}
                />
              </CardContent>
            </Card>
          </div>

          {/* Series superpuestas */}
          <div className="grid gap-5 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="text-base">
                  Cosechado acumulado ({todasReales ? 't' : 'unidades de grano'})
                </CardTitle>
              </CardHeader>
              <CardContent>
                <GraficaLineas
                  datos={seriesSuperpuestas.cosechado}
                  claveX="tick"
                  series={seriesConfig}
                  altura={260}
                  formatoY={todasReales ? (v) => `${v} t` : undefined}
                />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-base">
                  Tiempo ocioso acumulado (superpuesto)
                </CardTitle>
              </CardHeader>
              <CardContent>
                <GraficaLineas
                  datos={seriesSuperpuestas.ocioso}
                  claveX="tick"
                  series={seriesConfig}
                  altura={260}
                />
              </CardContent>
            </Card>
          </div>
        </>
      )}
    </div>
  )
}
