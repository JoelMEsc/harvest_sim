import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import {
  Activity as IconActivity,
  ArrowRight,
  Clock,
  DollarSign,
  Gauge,
  ListChecks,
  Server,
  ServerOff,
  Wheat,
} from 'lucide-react'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { ScrollArea } from '@/components/ui/scroll-area'
import { TarjetaKpi } from '@/components/comun/TarjetaKpi'
import { EstadoVacio } from '@/components/comun/EstadoVacio'
import { GraficaBarras } from '@/components/graficas/GraficaBarras'
import { useServidorLocal } from '@/hooks/useServidorLocal'
import {
  listarCorridas,
  obtenerEstadoGlobal,
  suscribirActividad,
} from '@/lib/firestore'
import {
  etiquetaEstrategia,
  etiquetaGrupo,
  formatoEntero,
  formatoFecha,
  formatoHoras,
  formatoMXN,
  formatoPorcentaje,
  formatoTiempoRelativo,
  formatoToneladas,
  horasRealesCorrida,
} from '@/lib/formato'
import type { Actividad, Corrida } from '@/types/datos'

const ORDEN_ESTRATEGIAS = [
  'base',
  'subasta',
  'anticipada',
  'anticipada_plus',
  'qlearning',
  'sarsa',
]

function prioridadGrupo(c: Corrida): number {
  if (c.grupo === 'principal') return c.escenario === 'escenario_g_real' ? 0 : 1
  if (c.grupo === 'estudio' || c.grupo === 'campo' || c.grupo === 'sesion') return 2
  return 3 // prueba
}

export function Resumen() {
  const { conectado, base, salud } = useServidorLocal()
  const [actividad, setActividad] = useState<Actividad[]>([])
  const [errorActividad, setErrorActividad] = useState<string | null>(null)

  const { data: corridas, isLoading } = useQuery({
    queryKey: ['corridas'],
    queryFn: listarCorridas,
  })

  const { data: estadoGlobal } = useQuery({
    queryKey: ['meta-estado'],
    queryFn: obtenerEstadoGlobal,
  })

  useEffect(() => {
    const unsub = suscribirActividad(
      10,
      (items) => {
        setActividad(items)
        setErrorActividad(null)
      },
      (err) => {
        setErrorActividad(err.message)
      },
    )
    return () => unsub()
  }, [])

  const kpis = useMemo(() => {
    const lista = corridas ?? []
    const soloGReal = lista.filter((c) => c.escenario === 'escenario_g_real')
    const gReal =
      soloGReal.length > 0
        ? soloGReal
        : lista.filter(
            (c) =>
              c.escenario.toLowerCase().includes('g_real') ||
              c.reales !== null,
          )
    const mejorGReal = gReal.reduce<(typeof lista)[number] | null>((acc, cur) => {
      const tCur = cur.metricas.tiempo_completacion ?? Infinity
      const tAcc = acc?.metricas.tiempo_completacion ?? Infinity
      return tCur < tAcc ? cur : acc
    }, null)

    const ocios = lista
      .map((c) => c.metricas.porcentaje_ocioso)
      .filter((v): v is number => typeof v === 'number' && Number.isFinite(v))
    const ocioMedio =
      ocios.length > 0 ? ocios.reduce((a, b) => a + b, 0) / ocios.length : null

    const toneladasTotal = lista.reduce(
      (acc, c) =>
        acc +
        (c.reales?.toneladas_entregadas ??
          c.economia?.toneladas_entregadas ??
          0),
      0,
    )

    const mejorGanancia = lista.reduce<number | null>((acc, c) => {
      const g = c.economia?.ganancia_cosecha
      if (typeof g !== 'number') return acc
      return acc === null || g > acc ? g : acc
    }, null)

    return {
      totalCorridas: estadoGlobal?.num_corridas ?? lista.length,
      mejorGReal,
      mejorGRealHoras: mejorGReal ? horasRealesCorrida(mejorGReal) : null,
      ocioMedio,
      toneladasTotal,
      mejorGanancia,
    }
  }, [corridas, estadoGlobal])

  // Priorizar grupo `principal` (G real) y luego las más recientes (evitar 6 de prueba seguidas)
  const ultimas6 = useMemo(() => {
    const lista = [...(corridas ?? [])]
    lista.sort((a, b) => {
      const pa = prioridadGrupo(a)
      const pb = prioridadGrupo(b)
      if (pa !== pb) return pa - pb
      const ta = new Date(a.creado).getTime() || 0
      const tb = new Date(b.creado).getTime() || 0
      return tb - ta
    })
    return lista.slice(0, 6)
  }, [corridas])

  // Gráfica pequeña: tiempo de completación por estrategia para `escenario_g_real`
  const datosGRealEstrategias = useMemo(() => {
    const gReal = (corridas ?? []).filter(
      (c) => c.escenario === 'escenario_g_real',
    )
    if (gReal.length === 0) return []
    const porEst = new Map<string, { suma: number; n: number }>()
    for (const c of gReal) {
      const t = c.metricas.tiempo_completacion
      if (typeof t !== 'number' || !Number.isFinite(t)) continue
      const prev = porEst.get(c.estrategia) ?? { suma: 0, n: 0 }
      porEst.set(c.estrategia, { suma: prev.suma + t, n: prev.n + 1 })
    }
    return Array.from(porEst.entries())
      .sort(([a], [b]) => {
        const ia = ORDEN_ESTRATEGIAS.indexOf(a)
        const ib = ORDEN_ESTRATEGIAS.indexOf(b)
        return (ia === -1 ? 99 : ia) - (ib === -1 ? 99 : ib)
      })
      .map(([est, acc]) => ({
        estrategia: etiquetaEstrategia(est),
        ticks: Math.round(acc.suma / acc.n),
      }))
  }, [corridas])

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h2 className="text-2xl font-bold tracking-tight">
            Panel de cosecha de maíz
          </h2>
          <p className="text-sm text-muted-foreground">
            Monitoreo de simulaciones multiagente, desempeño logístico y operación
            en campo.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button asChild variant="outline" size="sm">
            <Link to="/simulador">Abrir simulador</Link>
          </Button>
          <Button asChild size="sm">
            <Link to="/en-vivo">Sesión en vivo</Link>
          </Button>
        </div>
      </div>

      {/* KPIs principales */}
      {isLoading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-28 rounded-xl" />
          ))}
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <TarjetaKpi
            titulo="Corridas publicadas"
            valor={formatoEntero(kpis.totalCorridas)}
            subtitulo={
              estadoGlobal?.actualizado
                ? `Actualizado ${formatoTiempoRelativo(estadoGlobal.actualizado)}`
                : 'Catálogo en Firestore'
            }
            icono={<ListChecks className="size-4" />}
            acento="primario"
          />
          <TarjetaKpi
            titulo="Mejor tiempo G real"
            valor={
              kpis.mejorGReal
                ? kpis.mejorGRealHoras != null
                  ? formatoHoras(kpis.mejorGRealHoras)
                  : `${formatoEntero(kpis.mejorGReal.metricas.tiempo_completacion)} ticks`
                : '—'
            }
            subtitulo={
              kpis.mejorGReal
                ? `${formatoEntero(kpis.mejorGReal.metricas.tiempo_completacion)} ticks · ${etiquetaEstrategia(kpis.mejorGReal.estrategia)}`
                : 'Sin corridas G real aún'
            }
            icono={<Clock className="size-4" />}
            acento="azul"
          />
          <TarjetaKpi
            titulo="% ocioso promedio"
            valor={formatoPorcentaje(kpis.ocioMedio)}
            subtitulo="Promedio de cosechadoras"
            icono={<Gauge className="size-4" />}
            acento="neutro"
          />
          <TarjetaKpi
            titulo="Toneladas registradas"
            valor={kpis.toneladasTotal > 0 ? formatoToneladas(kpis.toneladasTotal) : '—'}
            subtitulo="Suma en corridas con escala real"
            icono={<Wheat className="size-4" />}
            acento="ambar"
          />
          <TarjetaKpi
            titulo="Mejor ganancia neta"
            valor={formatoMXN(kpis.mejorGanancia)}
            subtitulo="Evaluación económica de cosecha"
            icono={<DollarSign className="size-4" />}
            acento="primario"
          />
        </div>
      )}

      {/* Contenido principal: gráfica G real + últimas 6 corridas + barra derecha (servidor + actividad) */}
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-5 lg:col-span-2">
          {datosGRealEstrategias.length > 0 && (
            <Card>
              <CardHeader className="pb-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <CardTitle className="text-sm font-semibold">
                      Tiempo de completación por estrategia (Escenario G real)
                    </CardTitle>
                    <CardDescription className="text-xs">
                      Promedio en ticks desde el catálogo de resúmenes (menor es mejor).
                    </CardDescription>
                  </div>
                  <Button asChild variant="ghost" size="sm" className="h-7 gap-1 text-xs">
                    <Link to="/corridas">
                      Comparar <ArrowRight className="size-3" />
                    </Link>
                  </Button>
                </div>
              </CardHeader>
              <CardContent className="pt-1">
                <GraficaBarras
                  datos={datosGRealEstrategias}
                  claveCategoria="estrategia"
                  altura={210}
                  formatoY={(v) => formatoEntero(v)}
                  series={[
                    {
                      clave: 'ticks',
                      etiqueta: 'Tiempo (ticks)',
                      color: 'var(--chart-1)',
                    },
                  ]}
                />
              </CardContent>
            </Card>
          )}

          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-semibold tracking-tight">
                Últimas corridas
              </h3>
              <Button asChild variant="ghost" size="sm" className="gap-1 text-xs">
                <Link to="/corridas">
                  Ver todas <ArrowRight className="size-3.5" />
                </Link>
              </Button>
            </div>

            {isLoading ? (
              <div className="grid gap-4 sm:grid-cols-2">
                {Array.from({ length: 4 }).map((_, i) => (
                  <Skeleton key={i} className="h-40 rounded-xl" />
                ))}
              </div>
            ) : ultimas6.length === 0 ? (
              <EstadoVacio
                titulo="Aún no hay corridas publicadas"
                descripcion="Publica resultados de tus simulaciones en Firestore para explorar indicadores, mapas de calor y replays desde el navegador."
                comando="python tools/publicar_firestore.py --todo"
                accion={
                  <Button asChild size="sm" variant="outline">
                    <Link to="/simulador">O correr una simulación local</Link>
                  </Button>
                }
              />
            ) : (
              <div className="grid gap-4 sm:grid-cols-2">
                {ultimas6.map((c) => {
                  const horas = horasRealesCorrida(c)
                  return (
                    <Link
                      key={c.id}
                      to={`/corridas/${encodeURIComponent(c.id)}`}
                      className="group block"
                    >
                      <Card className="h-full transition-colors group-hover:border-primary/50 group-hover:bg-accent/20">
                        <CardHeader className="pb-2">
                          <div className="flex items-start justify-between gap-2">
                            <CardTitle className="line-clamp-1 text-sm font-semibold">
                              {c.titulo || c.escenario}
                            </CardTitle>
                            <Badge variant="secondary" className="shrink-0 text-[11px]">
                              {etiquetaEstrategia(c.estrategia)}
                            </Badge>
                          </div>
                          <CardDescription className="flex items-center gap-2 text-xs">
                            <span>{etiquetaGrupo(c.grupo)}</span>
                            <span>·</span>
                            <span>Semilla {c.seed}</span>
                            <span>·</span>
                            <span>{formatoFecha(c.creado)}</span>
                          </CardDescription>
                        </CardHeader>
                        <CardContent className="grid grid-cols-3 gap-2 pt-1 text-xs">
                          <div className="rounded-md bg-muted/50 p-2">
                            <p className="text-[11px] text-muted-foreground">Tiempo</p>
                            <p className="font-semibold">
                              {formatoEntero(c.metricas.tiempo_completacion)} ticks
                            </p>
                            {horas != null && (
                              <p className="text-[10px] text-muted-foreground">
                                {formatoHoras(horas)}
                              </p>
                            )}
                          </div>
                          <div className="rounded-md bg-muted/50 p-2">
                            <p className="text-[11px] text-muted-foreground">Ocio</p>
                            <p className="font-semibold">
                              {formatoPorcentaje(c.metricas.porcentaje_ocioso)}
                            </p>
                          </div>
                          <div className="rounded-md bg-muted/50 p-2">
                            <p className="text-[11px] text-muted-foreground">
                              {c.economia ? 'Ganancia' : 'Flota'}
                            </p>
                            <p className="truncate font-semibold">
                              {c.economia
                                ? formatoMXN(c.economia.ganancia_cosecha)
                                : `${c.mundo.num_cosechadoras}C + ${c.mundo.num_carros}T`}
                            </p>
                          </div>
                        </CardContent>
                      </Card>
                    </Link>
                  )
                })}
              </div>
            )}
          </div>
        </div>

        {/* Columna lateral: estado del servidor local + feed de actividad */}
        <div className="space-y-4">
          <Card>
            <CardHeader className="pb-3">
              <div className="flex items-center justify-between">
                <CardTitle className="text-sm font-semibold">
                  Servidor local FastAPI
                </CardTitle>
                <Badge variant={conectado ? 'default' : 'secondary'}>
                  {conectado ? 'Conectado' : 'Apagado'}
                </Badge>
              </div>
              <CardDescription className="truncate font-mono text-xs">
                {base}
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              {conectado ? (
                <div className="flex items-center gap-2 rounded-md bg-emerald-500/10 p-2.5 text-emerald-800 dark:text-emerald-300">
                  <Server className="size-4 shrink-0" />
                  <span>
                    Listo para simular, recomendar flota y transmitir sesiones en
                    vivo
                    {salud?.schema_version ? ` (esquema ${salud.schema_version})` : ''}.
                  </span>
                </div>
              ) : (
                <div className="space-y-2 rounded-md bg-muted/60 p-2.5 text-muted-foreground">
                  <div className="flex items-center gap-2 font-medium text-foreground">
                    <ServerOff className="size-4 shrink-0" />
                    <span>No se detectó servidor local</span>
                  </div>
                  <p>
                    Las consultas de Firestore funcionan normalmente. Para correr
                    simulaciones nuevas ejecuta{' '}
                    <code className="rounded bg-background px-1 py-0.5 font-mono">
                      bash scripts/servidor.sh
                    </code>
                    .
                  </p>
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-3">
              <div className="flex items-center justify-between">
                <CardTitle className="flex items-center gap-1.5 text-sm font-semibold">
                  <IconActivity className="size-4 text-primary" />
                  Actividad reciente
                </CardTitle>
                <Link
                  to="/telegram"
                  className="text-xs text-primary hover:underline"
                >
                  Ver feed completo
                </Link>
              </div>
            </CardHeader>
            <CardContent>
              {errorActividad ? (
                <p className="text-xs text-muted-foreground">
                  No se pudo suscribir al feed de actividad ({errorActividad}).
                </p>
              ) : actividad.length === 0 ? (
                <p className="py-6 text-center text-xs text-muted-foreground">
                  Sin eventos recientes en la colección{' '}
                  <code className="font-mono">actividad</code>.
                </p>
              ) : (
                <ScrollArea className="h-[300px] pr-3">
                  <div className="space-y-3">
                    {actividad.map((item) => (
                      <div
                        key={item.id}
                        className="rounded-lg border bg-card/60 p-2.5 text-xs"
                      >
                        <div className="mb-1 flex items-center justify-between gap-2">
                          <Badge
                            variant={item.origen === 'bot' ? 'default' : 'outline'}
                            className="px-1.5 py-0 text-[10px]"
                          >
                            {item.origen}
                          </Badge>
                          <span className="text-[11px] text-muted-foreground">
                            {formatoTiempoRelativo(item.creado)}
                          </span>
                        </div>
                        <p className="leading-snug text-foreground">
                          {item.mensaje}
                        </p>
                        {item.enlace && (
                          <Link
                            to={item.enlace}
                            className="mt-1 inline-flex items-center gap-1 text-[11px] font-medium text-primary hover:underline"
                          >
                            Abrir enlace <ArrowRight className="size-3" />
                          </Link>
                        )}
                      </div>
                    ))}
                  </div>
                </ScrollArea>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  )
}
