import { useMemo, useState } from 'react'
import { Link, useParams } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import {
  ArrowLeft,
  ChevronDown,
  ChevronRight,
  GitCompareArrows,
  Search,
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Input } from '@/components/ui/input'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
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
import { TarjetaKpi } from '@/components/comun/TarjetaKpi'
import { EstadoVacio } from '@/components/comun/EstadoVacio'
import { GraficaLineas } from '@/components/graficas/GraficaLineas'
import { GraficaBarras } from '@/components/graficas/GraficaBarras'
import { GanttAgentes } from '@/components/graficas/GanttAgentes'
import {
  colorEstadoAgente,
  etiquetaEstadoAgente,
} from '@/lib/estadosAgente'
import { MapaCalorCanvas } from '@/components/mapa/MapaCalorCanvas'
import { ReproductorReplay } from '@/components/mapa/ReproductorReplay'
import { obtenerCorrida } from '@/lib/firestore'
import {
  descripcionMetrica,
  etiquetaEstrategia,
  etiquetaGrupo,
  etiquetaMetrica,
  formatoDecimal,
  formatoEntero,
  formatoFecha,
  formatoFraccionPorcentaje,
  formatoGrano,
  formatoHectareas,
  formatoHoras,
  formatoMXN,
  formatoPorcentaje,
  formatoToneladas,
  formatoValorMetrica,
  tiempoRealDeTicks,
} from '@/lib/formato'

interface GrupoIndicadores {
  titulo: string
  acento: 'primario' | 'ambar' | 'azul' | 'neutro'
  claves: (string | string[])[]
}

const GRUPOS_INDICADORES: GrupoIndicadores[] = [
  {
    titulo: 'Tiempo',
    acento: 'azul',
    claves: [
      'tiempo_completacion',
      'tick_fin_cosecha',
      'tiempo_ocioso_total',
      'porcentaje_ocioso',
      'espera_promedio_por_ciclo',
      'num_ciclos',
    ],
  },
  {
    titulo: 'Grano',
    acento: 'ambar',
    claves: [
      'grano_cosechado_total',
      ['grano_total_entregado', 'grano_entregado_total'],
      'porcentaje_entregado',
      'toneladas_entregadas',
      'hectareas',
      'ha_por_hora',
    ],
  },
  {
    titulo: 'Coordinación',
    acento: 'primario',
    claves: [
      'servicios',
      'propuestas_por_servicio',
      'restricciones',
      'respuesta_promedio',
      ['mensajes_enviados', 'mensajes'],
      'ticks_bloqueados',
      'colisiones',
      'utilizacion_carro',
    ],
  },
  {
    titulo: 'Distancias y suelo',
    acento: 'neutro',
    claves: [
      ['distancia_total', 'distancia_recorrida'],
      'distancia_cosechadora_carro_promedio',
      'distancia_cosechadora_carro_minima',
      'distancia_cosechadora_carro_maxima',
      'metros_carro_camino',
      'metros_carro_rastrojo',
      'metros_carro_cultivo',
      'porcentaje_carro_rastrojo',
    ],
  },
  {
    titulo: 'Combustible',
    acento: 'ambar',
    claves: [
      'combustible_usado',
      'combustible_minimo',
      'recargas',
      'litros_por_ha',
      'litros_por_tonelada',
    ],
  },
  {
    titulo: 'Hileras y movimiento',
    acento: 'primario',
    claves: [
      'eficiencia_campo',
      'entradas_de_lado',
      'pasos_sobre_cultivo',
      'vueltas_instantaneas',
      'grano_en_marcha',
      'descargas_en_marcha',
    ],
  },
  {
    titulo: 'Costo J',
    acento: 'neutro',
    claves: ['costo_total'],
  },
]

const CLAVES_SUBTITULO_REAL = new Set([
  'tiempo_completacion',
  'tick_fin_cosecha',
  'tiempo_ocioso_total',
  'tiempo_ocioso_cosechadora',
])

export function CorridaDetalle() {
  const { id } = useParams<{ id: string }>()
  const [pestana, setPestana] = useState('indicadores')
  const [agenteSel, setAgenteSel] = useState<string>('')
  const [mostrarTodasMetricas, setMostrarTodasMetricas] = useState(false)
  const [busquedaMetrica, setBusquedaMetrica] = useState('')

  const { data: corrida, isLoading } = useQuery({
    queryKey: ['corrida', id],
    queryFn: () => obtenerCorrida(id ?? ''),
    enabled: Boolean(id),
  })

  const segundosPorTick = corrida?.mundo?.segundos_por_tick ?? null
  const esReal = segundosPorTick != null && segundosPorTick > 0

  // Fusiona `reales` y `metricas` sin duplicar claves
  const mapaMetricas = useMemo(() => {
    const mapa: Record<string, number> = {}
    if (corrida?.reales) {
      for (const [k, v] of Object.entries(corrida.reales)) {
        if (typeof v === 'number' && Number.isFinite(v)) mapa[k] = v
      }
    }
    if (corrida?.metricas) {
      for (const [k, v] of Object.entries(corrida.metricas)) {
        if (typeof v === 'number' && Number.isFinite(v)) mapa[k] = v
      }
    }
    return mapa
  }, [corrida])

  const gruposCurados = useMemo(() => {
    return GRUPOS_INDICADORES.map((grupo) => {
      const items: { clave: string; valor: number }[] = []
      for (const entrada of grupo.claves) {
        const candidatas = Array.isArray(entrada) ? entrada : [entrada]
        const encontrada = candidatas.find((c) => c in mapaMetricas)
        if (encontrada !== undefined) {
          items.push({ clave: encontrada, valor: mapaMetricas[encontrada] })
        }
      }
      return { ...grupo, items }
    }).filter((g) => g.items.length > 0)
  }, [mapaMetricas])

  const todasMetricasFiltradas = useMemo(() => {
    const q = busquedaMetrica.trim().toLowerCase()
    return Object.entries(mapaMetricas)
      .map(([clave, valor]) => ({
        clave,
        etiqueta: etiquetaMetrica(clave),
        valor,
        descripcion: descripcionMetrica(clave),
      }))
      .filter((item) => {
        if (!q) return true
        return (
          item.etiqueta.toLowerCase().includes(q) ||
          item.clave.toLowerCase().includes(q) ||
          item.descripcion.toLowerCase().includes(q)
        )
      })
      .sort((a, b) => a.etiqueta.localeCompare(b.etiqueta, 'es-MX'))
  }, [mapaMetricas, busquedaMetrica])

  const agentesDisponibles = useMemo(
    () => Object.keys(corrida?.series?.por_agente ?? {}),
    [corrida],
  )
  const agenteActivo = agenteSel || agentesDisponibles[0] || ''

  const datosGrano = useMemo(() => {
    if (!corrida?.series) return []
    const s = corrida.series
    const div = esReal ? 1000 : 1
    return s.tick.map((t, i) => ({
      tick: t,
      cosechado: Number(((s.cosechado_acumulado[i] ?? 0) / div).toFixed(esReal ? 2 : 0)),
      entregado: Number(((s.entregado_en_bodega[i] ?? 0) / div).toFixed(esReal ? 2 : 0)),
      en_transito: Number(((s.en_transito[i] ?? 0) / div).toFixed(esReal ? 2 : 0)),
    }))
  }, [corrida, esReal])

  const datosOcioYDistancia = useMemo(() => {
    if (!corrida?.series) return []
    const s = corrida.series
    return s.tick.map((t, i) => ({
      tick: t,
      ocioso: s.ocioso_acumulado[i] ?? 0,
      bloqueos: s.bloqueos_acumulados[i] ?? 0,
      distancia: s.distancia_cosechadora_carro[i] ?? null,
    }))
  }, [corrida])

  const datosAgente = useMemo(() => {
    if (!corrida?.series || !agenteActivo) return []
    const s = corrida.series
    const a = s.por_agente[agenteActivo]
    if (!a) return []
    return s.tick.map((t, i) => ({
      tick: t,
      carga: a.carga[i] ?? 0,
      combustible: a.combustible[i] ?? null,
      ocioso: a.ocioso_acumulado[i] ?? 0,
    }))
  }, [corrida, agenteActivo])

  const datosCostos = useMemo(() => {
    if (!corrida?.economia) return []
    const c = corrida.economia.costos
    return [
      { concepto: 'Renta cosechadoras', monto: c.renta_cosechadoras },
      { concepto: 'Renta carros', monto: c.renta_carros },
      { concepto: 'Diésel', monto: c.diesel },
      { concepto: 'Pérdidas retraso', monto: c.perdidas_por_retraso },
    ]
  }, [corrida])

  const datosTonPorDia = useMemo(() => {
    if (!corrida?.economia) return []
    return (corrida.economia.toneladas_por_dia ?? []).map((t, i) => ({
      dia: `Día ${i + 1}`,
      toneladas: t,
    }))
  }, [corrida])

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-10 w-72" />
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-28 rounded-xl" />
          ))}
        </div>
        <Skeleton className="h-96 rounded-xl" />
      </div>
    )
  }

  if (!corrida) {
    return (
      <EstadoVacio
        titulo="Corrida no encontrada"
        descripcion={`No encontramos ningún registro con ID "${id ?? ''}" en Firestore.`}
        accion={
          <Button asChild variant="outline" size="sm">
            <Link to="/corridas">Volver al listado</Link>
          </Button>
        }
      />
    )
  }

  return (
    <div className="space-y-6">
      {/* Encabezado de corrida */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <Button asChild variant="ghost" size="icon" className="size-8" aria-label="Volver a corridas">
              <Link to="/corridas">
                <ArrowLeft className="size-4" />
              </Link>
            </Button>
            <h2 className="text-xl font-bold tracking-tight sm:text-2xl">
              {corrida.titulo || corrida.escenario}
            </h2>
          </div>
          <div className="flex flex-wrap items-center gap-2 pl-10 text-xs text-muted-foreground">
            <Badge variant="secondary">{etiquetaEstrategia(corrida.estrategia)}</Badge>
            <Badge variant="outline">{etiquetaGrupo(corrida.grupo)}</Badge>
            <span>Semilla {corrida.seed}</span>
            <span>·</span>
            <span>
              {corrida.mundo.ancho}×{corrida.mundo.alto} celdas
              {corrida.mundo.hectareas
                ? ` (${formatoHectareas(corrida.mundo.hectareas)})`
                : ''}
            </span>
            <span>·</span>
            <span>
              {corrida.mundo.num_cosechadoras} cosechadoras +{' '}
              {corrida.mundo.num_carros} carros
            </span>
            <span>·</span>
            <span>{formatoFecha(corrida.creado)}</span>
          </div>
        </div>

        <Button asChild variant="outline" size="sm" className="gap-1.5 self-start">
          <Link to={`/comparar?ids=${encodeURIComponent(corrida.id)}`}>
            <GitCompareArrows className="size-4" />
            Comparar con otras
          </Link>
        </Button>
      </div>

      {/* Pestañas */}
      <Tabs value={pestana} onValueChange={setPestana} className="space-y-4">
        <TabsList className="flex h-auto flex-wrap justify-start gap-1">
          <TabsTrigger value="indicadores">Indicadores</TabsTrigger>
          <TabsTrigger value="series">Series</TabsTrigger>
          <TabsTrigger value="agentes">Agentes</TabsTrigger>
          <TabsTrigger value="mapas">Mapas</TabsTrigger>
          <TabsTrigger value="finanzas">Finanzas</TabsTrigger>
          <TabsTrigger value="replay">Replay</TabsTrigger>
        </TabsList>

        {/* 1. Indicadores */}
        <TabsContent value="indicadores" className="space-y-6">
          {gruposCurados.map((grupo) => (
            <section key={grupo.titulo} className="space-y-2.5">
              <h3 className="text-sm font-semibold tracking-tight text-muted-foreground">
                {grupo.titulo}
              </h3>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {grupo.items.map(({ clave, valor }) => {
                  const realSub =
                    esReal && CLAVES_SUBTITULO_REAL.has(clave)
                      ? tiempoRealDeTicks(valor, segundosPorTick)
                      : null
                  return (
                    <TarjetaKpi
                      key={clave}
                      titulo={etiquetaMetrica(clave)}
                      valor={formatoValorMetrica(clave, valor, {
                        segundosPorTick,
                        compacto: Boolean(realSub),
                      })}
                      subtitulo={realSub ? `${realSub} reales` : undefined}
                      tooltip={descripcionMetrica(clave)}
                      acento={grupo.acento}
                    />
                  )
                })}
              </div>
            </section>
          ))}

          {/* Acordeón con todas las métricas */}
          <Card className="overflow-hidden">
            <button
              type="button"
              onClick={() => setMostrarTodasMetricas((v) => !v)}
              className="flex w-full items-center justify-between px-6 py-4 text-left transition-colors hover:bg-muted/40"
              aria-expanded={mostrarTodasMetricas}
            >
              <div>
                <h3 className="text-sm font-semibold">
                  Todas las métricas ({Object.keys(mapaMetricas).length})
                </h3>
                <p className="text-xs text-muted-foreground">
                  Listado completo sin duplicados, ordenado alfabéticamente con búsqueda.
                </p>
              </div>
              {mostrarTodasMetricas ? (
                <ChevronDown className="size-4 shrink-0 text-muted-foreground" />
              ) : (
                <ChevronRight className="size-4 shrink-0 text-muted-foreground" />
              )}
            </button>

            {mostrarTodasMetricas && (
              <CardContent className="space-y-3 border-t pt-4">
                <div className="relative max-w-sm">
                  <Search className="pointer-events-none absolute top-2.5 left-2.5 size-4 text-muted-foreground" />
                  <Input
                    value={busquedaMetrica}
                    onChange={(e) => setBusquedaMetrica(e.target.value)}
                    placeholder="Buscar métrica o clave…"
                    className="pl-8"
                    aria-label="Buscar en todas las métricas"
                  />
                </div>
                <div className="overflow-x-auto">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Métrica</TableHead>
                        <TableHead>Clave</TableHead>
                        <TableHead className="text-right">Valor</TableHead>
                        <TableHead className="hidden md:table-cell">
                          Descripción
                        </TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {todasMetricasFiltradas.map((item) => (
                        <TableRow key={item.clave}>
                          <TableCell className="font-medium">
                            {item.etiqueta}
                          </TableCell>
                          <TableCell className="font-mono text-xs text-muted-foreground">
                            {item.clave}
                          </TableCell>
                          <TableCell className="text-right font-mono text-xs font-semibold">
                            {formatoValorMetrica(item.clave, item.valor, {
                              segundosPorTick,
                            })}
                          </TableCell>
                          <TableCell className="hidden max-w-md text-xs text-muted-foreground md:table-cell">
                            {item.descripcion}
                          </TableCell>
                        </TableRow>
                      ))}
                      {todasMetricasFiltradas.length === 0 && (
                        <TableRow>
                          <TableCell
                            colSpan={4}
                            className="py-6 text-center text-xs text-muted-foreground"
                          >
                            No hay métricas que coincidan con «{busquedaMetrica}».
                          </TableCell>
                        </TableRow>
                      )}
                    </TableBody>
                  </Table>
                </div>
              </CardContent>
            )}
          </Card>
        </TabsContent>

        {/* 2. Series */}
        <TabsContent value="series" className="space-y-5">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">
                Flujo de grano: cosechado vs. entregado vs. en tránsito
              </CardTitle>
              <CardDescription>
                Evolución acumulada a lo largo de la simulación (
                {esReal ? 'en toneladas' : 'en unidades de grano'}).
              </CardDescription>
            </CardHeader>
            <CardContent>
              <GraficaLineas
                datos={datosGrano}
                claveX="tick"
                altura={280}
                formatoY={esReal ? (v) => `${v} t` : undefined}
                series={[
                  {
                    clave: 'cosechado',
                    etiqueta: 'Cosechado acumulado',
                    color: 'var(--chart-1)',
                  },
                  {
                    clave: 'entregado',
                    etiqueta: 'Entregado en bodega',
                    color: 'var(--chart-2)',
                  },
                  {
                    clave: 'en_transito',
                    etiqueta: 'En tránsito',
                    color: 'var(--chart-3)',
                    punteada: true,
                  },
                ]}
              />
            </CardContent>
          </Card>

          <div className="grid gap-5 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="text-base">
                  Tiempo ocioso y bloqueos acumulados
                </CardTitle>
              </CardHeader>
              <CardContent>
                <GraficaLineas
                  datos={datosOcioYDistancia}
                  claveX="tick"
                  altura={240}
                  series={[
                    {
                      clave: 'ocioso',
                      etiqueta: 'Ocioso acumulado',
                      color: 'var(--chart-4)',
                    },
                    {
                      clave: 'bloqueos',
                      etiqueta: 'Bloqueos',
                      color: 'var(--chart-5)',
                      punteada: true,
                    },
                  ]}
                />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-base">
                  Distancia cosechadora–carro
                </CardTitle>
              </CardHeader>
              <CardContent>
                <GraficaLineas
                  datos={datosOcioYDistancia}
                  claveX="tick"
                  altura={240}
                  series={[
                    {
                      clave: 'distancia',
                      etiqueta: 'Distancia media (celdas)',
                      color: 'var(--chart-3)',
                    },
                  ]}
                />
              </CardContent>
            </Card>
          </div>

          {agentesDisponibles.length > 0 && (
            <Card>
              <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <CardTitle className="text-base">
                    Carga y combustible por agente
                  </CardTitle>
                  <CardDescription>
                    Inspecciona el comportamiento individual de cada máquina.
                  </CardDescription>
                </div>
                <Select value={agenteActivo} onValueChange={setAgenteSel}>
                  <SelectTrigger className="w-44" aria-label="Seleccionar agente">
                    <SelectValue placeholder="Agente" />
                  </SelectTrigger>
                  <SelectContent>
                    {agentesDisponibles.map((ag) => (
                      <SelectItem key={ag} value={ag}>
                        Agente {ag}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </CardHeader>
              <CardContent>
                <GraficaLineas
                  datos={datosAgente}
                  claveX="tick"
                  altura={260}
                  series={[
                    {
                      clave: 'carga',
                      etiqueta: 'Carga de grano',
                      color: 'var(--chart-2)',
                    },
                    {
                      clave: 'combustible',
                      etiqueta: 'Combustible (L)',
                      color: 'var(--chart-3)',
                    },
                  ]}
                />
              </CardContent>
            </Card>
          )}
        </TabsContent>

        {/* 3. Agentes */}
        <TabsContent value="agentes" className="space-y-5">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">
                Diagrama de Gantt por agente
              </CardTitle>
              <CardDescription>
                Tramos de estado a lo largo de la corrida. Pasa el cursor sobre cada
                bloque para ver los ticks exactos.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <GanttAgentes
                agentes={corrida.agentes ?? []}
                ticksTotales={corrida.metricas.tiempo_completacion}
                segundosPorTick={segundosPorTick}
              />
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">
                Distribución de ticks por estado
              </CardTitle>
            </CardHeader>
            <CardContent className="overflow-x-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Agente</TableHead>
                    <TableHead>Tipo</TableHead>
                    <TableHead className="text-right">Capacidad</TableHead>
                    <TableHead>Desglose de estados (ticks)</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {(corrida.agentes ?? []).map((ag) => {
                    const total = Object.values(ag.ticks_por_estado).reduce(
                      (a, b) => a + b,
                      0,
                    )
                    return (
                      <TableRow key={ag.id}>
                        <TableCell className="font-mono font-semibold">
                          {ag.id}
                        </TableCell>
                        <TableCell>
                          <Badge variant="outline">
                            {ag.tipo === 'COSECHADORA' ? 'Cosechadora' : 'Carro tolva'}
                          </Badge>
                        </TableCell>
                        <TableCell className="text-right font-mono text-xs">
                          {formatoGrano(ag.capacidad, esReal, true)}
                        </TableCell>
                        <TableCell>
                          <div className="flex flex-wrap gap-1.5">
                            {Object.entries(ag.ticks_por_estado).map(([est, val]) => {
                              const pct = total > 0 ? (val / total) * 100 : 0
                              return (
                                <Badge
                                  key={est}
                                  variant="secondary"
                                  className="inline-flex items-center gap-1.5 font-normal"
                                >
                                  <span
                                    className="size-2 shrink-0 rounded-xs"
                                    style={{ backgroundColor: colorEstadoAgente(est) }}
                                  />
                                  <span>
                                    {etiquetaEstadoAgente(est)}: {formatoEntero(val)}{' '}
                                    ticks ({formatoPorcentaje(pct)})
                                  </span>
                                </Badge>
                              )
                            })}
                          </div>
                        </TableCell>
                      </TableRow>
                    )
                  })}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </TabsContent>

        {/* 4. Mapas */}
        <TabsContent value="mapas" className="grid gap-5 lg:grid-cols-2">
          <Card>
            <CardContent className="pt-5">
              {corrida.mapas?.espera ? (
                <MapaCalorCanvas
                  mapa={corrida.mapas.espera}
                  titulo="Mapa de calor de espera"
                  descripcion="Zonas donde las cosechadoras permanecieron detenidas esperando tolva."
                  escala="espera"
                />
              ) : (
                <p className="text-sm text-muted-foreground">
                  Sin datos de mapa de espera.
                </p>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardContent className="pt-5">
              {corrida.mapas?.trafico ? (
                <MapaCalorCanvas
                  mapa={corrida.mapas.trafico}
                  titulo="Mapa de calor de tráfico"
                  descripcion="Frecuencia de paso de cosechadoras y carros tolva sobre el terreno."
                  escala="trafico"
                />
              ) : (
                <p className="text-sm text-muted-foreground">
                  Sin datos de mapa de tráfico.
                </p>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        {/* 5. Finanzas */}
        <TabsContent value="finanzas" className="space-y-5">
          {!corrida.economia ? (
            <EstadoVacio
              titulo="Sin evaluación económica en esta corrida"
              descripcion="El módulo económico se calcula en escenarios calibrados a escala real (como Escenario G real) o en campos nuevos desde el Simulador."
            />
          ) : (
            <>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <TarjetaKpi
                  titulo="Ganancia de cosecha"
                  valor={formatoMXN(corrida.economia.ganancia_cosecha)}
                  subtitulo={`Margen: ${
                    Math.abs(corrida.economia.margen_cosecha) <= 1
                      ? formatoFraccionPorcentaje(corrida.economia.margen_cosecha)
                      : formatoPorcentaje(corrida.economia.margen_cosecha)
                  }`}
                  acento="primario"
                />
                <TarjetaKpi
                  titulo="Valor de cosecha"
                  valor={formatoMXN(corrida.economia.valor_cosecha)}
                  subtitulo={`${formatoToneladas(corrida.economia.toneladas_entregadas)} entregadas`}
                  acento="ambar"
                />
                <TarjetaKpi
                  titulo="Costo total de cosecha"
                  valor={formatoMXN(corrida.economia.costos.total_cosecha)}
                  subtitulo={`Modo de cobro: por ${corrida.economia.modo_cobro}`}
                  acento="azul"
                />
                <TarjetaKpi
                  titulo="Punto de equilibrio"
                  valor={`${formatoDecimal(corrida.economia.punto_de_equilibrio_t_ha, 2)} t/ha`}
                  subtitulo={`${formatoHoras(corrida.economia.horas)} · ${formatoDecimal(corrida.economia.litros_por_ha, 1)} L/ha`}
                  acento="neutro"
                />
              </div>

              <div className="grid gap-5 lg:grid-cols-2">
                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">
                      Desglose de costos de cosecha (MXN)
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <GraficaBarras
                      datos={datosCostos}
                      claveCategoria="concepto"
                      series={[
                        {
                          clave: 'monto',
                          etiqueta: 'Costo (MXN)',
                          color: 'var(--chart-4)',
                        },
                      ]}
                      formatoY={(v) => formatoMXN(v)}
                    />
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">
                      Toneladas entregadas por día
                    </CardTitle>
                    <CardDescription>
                      Avance diario ({formatoDecimal(corrida.economia.ha_por_dia, 1)} ha/día ·{' '}
                      {formatoToneladas(corrida.economia.toneladas_perdidas)} perdidas por retraso)
                    </CardDescription>
                  </CardHeader>
                  <CardContent>
                    <GraficaBarras
                      datos={datosTonPorDia}
                      claveCategoria="dia"
                      series={[
                        {
                          clave: 'toneladas',
                          etiqueta: 'Toneladas (t)',
                          color: 'var(--chart-2)',
                        },
                      ]}
                    />
                  </CardContent>
                </Card>
              </div>
            </>
          )}
        </TabsContent>

        {/* 6. Replay (carga perezosa cuando se activa la pestaña) */}
        <TabsContent value="replay">
          {pestana === 'replay' && (
            <ReproductorReplay
              corridaId={corrida.id}
              replayTrozos={corrida.replay_trozos}
              segundosPorTick={corrida.mundo.segundos_por_tick}
            />
          )}
        </TabsContent>
      </Tabs>
    </div>
  )
}
