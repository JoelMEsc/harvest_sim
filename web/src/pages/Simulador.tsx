import { useEffect, useMemo, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  AlertTriangle,
  CheckCircle2,
  Loader2,
  Play,
  RefreshCw,
  Sparkles,
  UploadCloud,
} from 'lucide-react'
import { toast } from 'sonner'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Progress } from '@/components/ui/progress'
import {
  Select,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectLabel,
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
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { TarjetaKpi } from '@/components/comun/TarjetaKpi'
import { GraficaBarras } from '@/components/graficas/GraficaBarras'
import { useServidorLocal } from '@/hooks/useServidorLocal'
import {
  api,
  ErrorApi,
  type EscenarioInfo,
  type JobRecomendacion,
} from '@/lib/api'
import {
  etiquetaEstrategia,
  etiquetaMetrica,
  formatoDecimal,
  formatoFraccionPorcentaje,
  formatoHectareas,
  formatoHoras,
  formatoMXN,
  formatoPorcentaje,
  formatoToneladas,
  formatoValorMetrica,
} from '@/lib/formato'
import type { Economia } from '@/types/datos'

interface ResumenResultadoSim {
  id?: string
  metricas: Record<string, number>
  reales?: Record<string, number> | null
  economia?: Economia | null
}

const ESTRATEGIAS_DEFECTO = [
  'base',
  'subasta',
  'anticipada',
  'anticipada_plus',
  'qlearning',
  'sarsa',
]

export function Simulador() {
  const { conectado, estado: estadoServidor, base, reintentar } = useServidorLocal()

  const { data: catalogo } = useQuery({
    queryKey: ['api-escenarios'],
    queryFn: () => api.escenarios(),
    enabled: conectado,
  })

  const { data: limites } = useQuery({
    queryKey: ['api-limites-campo'],
    queryFn: () => api.limitesCampo(),
    enabled: conectado,
  })

  // Pestaña 1: Escenario
  const [escenarioSel, setEscenarioSel] = useState('')
  const [estrategiaEsc, setEstrategiaEsc] = useState('anticipada_plus')
  const [seedEsc, setSeedEsc] = useState(0)
  const [corriendoEsc, setCorriendoEsc] = useState(false)
  const [publicandoEsc, setPublicandoEsc] = useState(false)
  const [resultadoEsc, setResultadoEsc] = useState<ResumenResultadoSim | null>(null)
  const ultimoTraceEscRef = useRef<unknown>(null)

  // Pestaña 2: Campo nuevo
  const [largoM, setLargoM] = useState(600)
  const [anchoM, setAnchoM] = useState(400)
  const [cosechadoras, setCosechadoras] = useState(2)
  const [carros, setCarros] = useState(2)
  const [estrategiaCampo, setEstrategiaCampo] = useState('anticipada_plus')
  const [modoCobro, setModoCobro] = useState<'hora' | 'dia' | 'ha'>('hora')
  const [seedCampo, setSeedCampo] = useState(0)
  const [corriendoCampo, setCorriendoCampo] = useState(false)
  const [resultadoCampo, setResultadoCampo] = useState<{
    metricas: Record<string, number>
    economia: Economia | null
  } | null>(null)

  // Pestaña 3: Recomendar flota
  const [recLargo, setRecLargo] = useState(800)
  const [recAncho, setRecAncho] = useState(500)
  const [recPlazo, setRecPlazo] = useState('')
  const [recMaxCos, setRecMaxCos] = useState(3)
  const [recMaxCarros, setRecMaxCarros] = useState(4)
  const [recSeeds, setRecSeeds] = useState(3)
  const [recMaxCand, setRecMaxCand] = useState(8)
  const [recModo, setRecModo] = useState<'hora' | 'dia' | 'ha'>('hora')
  const [jobRec, setJobRec] = useState<JobRecomendacion | null>(null)
  const [iniciandoRec, setIniciandoRec] = useState(false)

  const escenariosAgrupados = useMemo(() => {
    const lista = catalogo?.escenarios ?? []
    const grupos = new Map<string, EscenarioInfo[]>()
    for (const esc of lista) {
      const g = esc.grupo || 'general'
      const arr = grupos.get(g) ?? []
      arr.push(esc)
      grupos.set(g, arr)
    }
    return Array.from(grupos.entries())
  }, [catalogo])

  const escenarioActual =
    escenarioSel ||
    catalogo?.escenarios.find((e) => e.recomendado)?.nombre ||
    catalogo?.escenarios[0]?.nombre ||
    ''

  const estrategiasLista =
    catalogo?.estrategias && catalogo.estrategias.length > 0
      ? catalogo.estrategias
      : ESTRATEGIAS_DEFECTO

  // Polling de recomendación cada 2 s
  useEffect(() => {
    if (
      !jobRec ||
      jobRec.estado === 'terminada' ||
      jobRec.estado === 'error'
    ) {
      return
    }
    const id = window.setInterval(async () => {
      try {
        const actualizado = await api.estadoRecomendacion(jobRec.id)
        setJobRec(actualizado)
        if (actualizado.estado === 'terminada') {
          toast.success('Recomendación de flota completada.')
        } else if (actualizado.estado === 'error') {
          toast.error(actualizado.error ?? 'Error al calcular la recomendación.')
        }
      } catch (err) {
        toast.error(
          err instanceof Error
            ? err.message
            : 'Se perdió conexión al consultar el avance.',
        )
      }
    }, 2000)
    return () => window.clearInterval(id)
  }, [jobRec])

  const correrEscenario = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!escenarioActual) return
    setCorriendoEsc(true)
    ultimoTraceEscRef.current = null
    try {
      const trace = await api.simular({
        escenario: escenarioActual,
        estrategia: estrategiaEsc,
        seed: Number(seedEsc) || 0,
      })
      ultimoTraceEscRef.current = trace
      setResultadoEsc({
        id: typeof trace.id === 'string' ? trace.id : undefined,
        metricas: trace.metricas ?? {},
        reales: trace.reales ?? null,
        economia: trace.economia ?? null,
      })
      toast.success('Simulación terminada.')
    } catch (err) {
      toast.error(
        err instanceof Error ? err.message : 'Error al ejecutar la simulación.',
      )
    } finally {
      setCorriendoEsc(false)
    }
  }

  const publicarEnDashboard = async () => {
    if (!resultadoEsc) return
    setPublicandoEsc(true)
    try {
      const payload = resultadoEsc.id
        ? { corrida: resultadoEsc.id }
        : { trace: ultimoTraceEscRef.current }
      const resp = await api.publicar(payload)
      toast.success(`Corrida publicada en Firestore con ID ${resp.id}.`)
    } catch (err) {
      if (err instanceof ErrorApi && (err.status === 404 || err.status === 501)) {
        toast.info(
          'El endpoint /api/publicar aún no está habilitado en este servidor local.',
        )
      } else {
        toast.error(
          err instanceof Error ? err.message : 'No se pudo publicar la corrida.',
        )
      }
    } finally {
      setPublicandoEsc(false)
    }
  }

  const correrCampoNuevo = async (e: React.FormEvent) => {
    e.preventDefault()
    const ha = (largoM * anchoM) / 10_000
    if (limites) {
      if (largoM < limites.lado_minimo_m || anchoM < limites.lado_minimo_m) {
        toast.error(
          `El lado mínimo permitido es de ${limites.lado_minimo_m} m.`,
        )
        return
      }
      if (ha > limites.hectareas_max) {
        toast.error(
          `La superficie (${formatoHectareas(ha)}) supera el límite de ${limites.hectareas_max} ha.`,
        )
        return
      }
    }

    setCorriendoCampo(true)
    try {
      const baseBody = {
        campo: { largo_m: Number(largoM), ancho_m: Number(anchoM) },
        cosechadoras: Number(cosechadoras),
        carros: Number(carros),
        seed: Number(seedCampo) || 0,
        estrategia: estrategiaCampo,
      }
      const [sim, econ] = await Promise.all([
        api.simular(baseBody),
        api.economia({ ...baseBody, modo: modoCobro }).catch(() => null),
      ])
      setResultadoCampo({
        metricas: sim.metricas ?? {},
        economia: econ ?? sim.economia ?? null,
      })
      toast.success('Simulación y evaluación económica completadas.')
    } catch (err) {
      toast.error(
        err instanceof Error
          ? err.message
          : 'Error al simular el campo personalizado.',
      )
    } finally {
      setCorriendoCampo(false)
    }
  }

  const iniciarRecomendacion = async (e: React.FormEvent) => {
    e.preventDefault()
    setIniciandoRec(true)
    try {
      const job = await api.iniciarRecomendacion({
        campo: { largo_m: Number(recLargo), ancho_m: Number(recAncho) },
        plazo_dias: recPlazo.trim() ? Number(recPlazo) : undefined,
        max_cosechadoras: Number(recMaxCos),
        max_carros: Number(recMaxCarros),
        seeds: Number(recSeeds),
        max_candidatas: Number(recMaxCand),
        modo: recModo,
      })
      setJobRec(job)
      toast.info('Evaluación de flotas iniciada…')
    } catch (err) {
      toast.error(
        err instanceof Error
          ? err.message
          : 'No se pudo iniciar la recomendación.',
      )
    } finally {
      setIniciandoRec(false)
    }
  }

  const haCampo = (largoM * anchoM) / 10_000
  const haRec = (recLargo * recAncho) / 10_000

  const datosFlotasGrafica = useMemo(() => {
    const flotas = jobRec?.resultado?.flotas ?? []
    return flotas.map((f) => ({
      flota: `${f.flota.cosechadoras}C + ${f.flota.carros}T`,
      ganancia: Math.round(f.ganancia_media),
      horas: Number(f.horas_medias.toFixed(1)),
    }))
  }, [jobRec])

  const progresoRec =
    jobRec?.avance && jobRec.avance.total > 0
      ? Math.round((jobRec.avance.hechas / jobRec.avance.total) * 100)
      : jobRec?.estado === 'terminada'
        ? 100
        : 10

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold tracking-tight">Simulador local</h2>
        <p className="text-sm text-muted-foreground">
          Ejecuta escenarios calibrados, diseña campos a medida con análisis
          económico y encuentra la flota óptima para tu terreno.
        </p>
      </div>

      {!conectado && (
        <Alert variant="destructive">
          <AlertTriangle className="size-4" />
          <AlertTitle>
            {estadoServidor === 'verificando'
              ? 'Buscando servidor local FastAPI…'
              : 'Servidor local FastAPI no disponible'}
          </AlertTitle>
          <AlertDescription className="space-y-2">
            <p>
              Esta vista requiere el motor de simulación ejecutándose en tu
              equipo (<code className="font-mono text-xs">{base}</code>).
              Mientras no haya servidor local, puedes explorar las corridas y
              experimentos ya publicados en Firestore.
            </p>
            <div className="flex flex-wrap items-center gap-2 pt-0.5">
              <code className="inline-block rounded bg-background/80 px-2 py-1 font-mono text-xs text-foreground">
                bash scripts/servidor.sh
              </code>
              <Button
                type="button"
                variant="outline"
                size="sm"
                className="h-7 gap-1.5 bg-background text-xs text-foreground"
                onClick={() => void reintentar()}
              >
                <RefreshCw className="size-3" />
                Reintentar conexión
              </Button>
            </div>
          </AlertDescription>
        </Alert>
      )}

      <Tabs defaultValue="escenario" className="space-y-4">
        <TabsList>
          <TabsTrigger value="escenario">Escenario</TabsTrigger>
          <TabsTrigger value="campo">Campo nuevo</TabsTrigger>
          <TabsTrigger value="recomendar">Recomendar flota</TabsTrigger>
        </TabsList>

        {/* PESTAÑA 1: ESCENARIO */}
        <TabsContent value="escenario" className="space-y-5">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">
                Correr escenario predefinido
              </CardTitle>
              <CardDescription>
                Selecciona un escenario del catálogo del simulador, una
                estrategia de coordinación y una semilla.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form
                onSubmit={correrEscenario}
                className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4"
              >
                <div className="space-y-2 sm:col-span-2">
                  <Label htmlFor="sel-escenario">Escenario</Label>
                  <Select
                    value={escenarioActual}
                    onValueChange={setEscenarioSel}
                    disabled={!conectado}
                  >
                    <SelectTrigger id="sel-escenario">
                      <SelectValue placeholder="Selecciona un escenario…" />
                    </SelectTrigger>
                    <SelectContent>
                      {escenariosAgrupados.map(([grupo, items]) => (
                        <SelectGroup key={grupo}>
                          <SelectLabel>
                            {catalogo?.grupos?.[grupo] ?? grupo}
                          </SelectLabel>
                          {items.map((esc) => (
                            <SelectItem key={esc.nombre} value={esc.nombre}>
                              {esc.titulo || esc.nombre}
                              {esc.recomendado ? ' ★' : ''}
                            </SelectItem>
                          ))}
                        </SelectGroup>
                      ))}
                    </SelectContent>
                  </Select>
                </div>

                <div className="space-y-2">
                  <Label htmlFor="sel-estrategia">Estrategia</Label>
                  <Select
                    value={estrategiaEsc}
                    onValueChange={setEstrategiaEsc}
                    disabled={!conectado}
                  >
                    <SelectTrigger id="sel-estrategia">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {estrategiasLista.map((est) => (
                        <SelectItem key={est} value={est}>
                          {etiquetaEstrategia(est)}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>

                <div className="space-y-2">
                  <Label htmlFor="inp-seed">Semilla</Label>
                  <Input
                    id="inp-seed"
                    type="number"
                    min={0}
                    value={seedEsc}
                    onChange={(e) => setSeedEsc(Number(e.target.value))}
                    disabled={!conectado}
                  />
                </div>

                <div className="flex flex-wrap items-center gap-2 sm:col-span-2 lg:col-span-4">
                  <Button
                    type="submit"
                    disabled={!conectado || corriendoEsc || !escenarioActual}
                  >
                    {corriendoEsc ? (
                      <Loader2 className="mr-2 size-4 animate-spin" />
                    ) : (
                      <Play className="mr-2 size-4" />
                    )}
                    {corriendoEsc ? 'Simulando…' : 'Ejecutar simulación'}
                  </Button>

                  {resultadoEsc && (
                    <Button
                      type="button"
                      variant="outline"
                      disabled={publicandoEsc}
                      onClick={() => void publicarEnDashboard()}
                    >
                      {publicandoEsc ? (
                        <Loader2 className="mr-2 size-4 animate-spin" />
                      ) : (
                        <UploadCloud className="mr-2 size-4" />
                      )}
                      Publicar en el dashboard
                    </Button>
                  )}
                </div>
              </form>
            </CardContent>
          </Card>

          {resultadoEsc && (
            <div className="space-y-4">
              <h3 className="text-sm font-semibold text-muted-foreground">
                Indicadores de la corrida
              </h3>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {Object.entries(resultadoEsc.metricas).map(([k, v]) => (
                  <TarjetaKpi
                    key={k}
                    titulo={etiquetaMetrica(k)}
                    valor={formatoValorMetrica(k, v)}
                  />
                ))}
              </div>
            </div>
          )}
        </TabsContent>

        {/* PESTAÑA 2: CAMPO NUEVO */}
        <TabsContent value="campo" className="space-y-5">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">
                Simular campo personalizado + economía
              </CardTitle>
              <CardDescription>
                Superficie estimada: <strong>{formatoHectareas(haCampo)}</strong>
                {limites
                  ? ` (mín. ${limites.lado_minimo_m} m por lado, máx. ${limites.hectareas_max} ha)`
                  : ''}
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form
                onSubmit={correrCampoNuevo}
                className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4"
              >
                <div className="space-y-2">
                  <Label htmlFor="campo-largo">Largo (m)</Label>
                  <Input
                    id="campo-largo"
                    type="number"
                    min={limites?.lado_minimo_m ?? 100}
                    value={largoM}
                    onChange={(e) => setLargoM(Number(e.target.value))}
                    disabled={!conectado}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="campo-ancho">Ancho (m)</Label>
                  <Input
                    id="campo-ancho"
                    type="number"
                    min={limites?.lado_minimo_m ?? 100}
                    value={anchoM}
                    onChange={(e) => setAnchoM(Number(e.target.value))}
                    disabled={!conectado}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="campo-cos">Cosechadoras</Label>
                  <Input
                    id="campo-cos"
                    type="number"
                    min={1}
                    max={limites?.max_cosechadoras ?? 6}
                    value={cosechadoras}
                    onChange={(e) => setCosechadoras(Number(e.target.value))}
                    disabled={!conectado}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="campo-carros">Carros tolva</Label>
                  <Input
                    id="campo-carros"
                    type="number"
                    min={1}
                    max={limites?.max_carros ?? 8}
                    value={carros}
                    onChange={(e) => setCarros(Number(e.target.value))}
                    disabled={!conectado}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="campo-est">Estrategia</Label>
                  <Select
                    value={estrategiaCampo}
                    onValueChange={setEstrategiaCampo}
                    disabled={!conectado}
                  >
                    <SelectTrigger id="campo-est">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {estrategiasLista.map((est) => (
                        <SelectItem key={est} value={est}>
                          {etiquetaEstrategia(est)}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-2">
                  <Label htmlFor="campo-modo">Modo de cobro</Label>
                  <Select
                    value={modoCobro}
                    onValueChange={(v) => setModoCobro(v as 'hora' | 'dia' | 'ha')}
                    disabled={!conectado}
                  >
                    <SelectTrigger id="campo-modo">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {(limites?.modos_de_cobro ?? ['hora', 'dia', 'ha']).map(
                        (m) => (
                          <SelectItem key={m} value={m}>
                            Por {m === 'ha' ? 'hectárea' : m}
                          </SelectItem>
                        ),
                      )}
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-2">
                  <Label htmlFor="campo-seed">Semilla</Label>
                  <Input
                    id="campo-seed"
                    type="number"
                    min={0}
                    value={seedCampo}
                    onChange={(e) => setSeedCampo(Number(e.target.value))}
                    disabled={!conectado}
                  />
                </div>
                <div className="flex items-end">
                  <Button
                    type="submit"
                    className="w-full"
                    disabled={!conectado || corriendoCampo}
                  >
                    {corriendoCampo ? (
                      <Loader2 className="mr-2 size-4 animate-spin" />
                    ) : (
                      <Play className="mr-2 size-4" />
                    )}
                    {corriendoCampo ? 'Calculando…' : 'Simular y costear'}
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>

          {resultadoCampo && (
            <div className="space-y-4">
              {resultadoCampo.economia && (
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                  <TarjetaKpi
                    titulo="Ganancia de cosecha"
                    valor={formatoMXN(resultadoCampo.economia.ganancia_cosecha)}
                    subtitulo={`Margen ${
                      Math.abs(resultadoCampo.economia.margen_cosecha) <= 1
                        ? formatoFraccionPorcentaje(resultadoCampo.economia.margen_cosecha)
                        : formatoPorcentaje(resultadoCampo.economia.margen_cosecha)
                    }`}
                    acento="primario"
                  />
                  <TarjetaKpi
                    titulo="Costo total de cosecha"
                    valor={formatoMXN(
                      resultadoCampo.economia.costos.total_cosecha,
                    )}
                    subtitulo={`${formatoDecimal(resultadoCampo.economia.litros_por_ha, 1)} L/ha`}
                    acento="azul"
                  />
                  <TarjetaKpi
                    titulo="Toneladas entregadas"
                    valor={formatoToneladas(
                      resultadoCampo.economia.toneladas_entregadas,
                    )}
                    subtitulo={`Valor ${formatoMXN(resultadoCampo.economia.valor_cosecha)}`}
                    acento="ambar"
                  />
                  <TarjetaKpi
                    titulo="Duración estimada"
                    valor={formatoHoras(resultadoCampo.economia.horas)}
                    subtitulo={`${formatoDecimal(resultadoCampo.economia.dias, 2)} días · ${formatoDecimal(resultadoCampo.economia.ha_por_dia, 1)} ha/día`}
                    acento="neutro"
                  />
                </div>
              )}

              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {Object.entries(resultadoCampo.metricas)
                  .slice(0, 8)
                  .map(([k, v]) => (
                    <TarjetaKpi
                      key={k}
                      titulo={etiquetaMetrica(k)}
                      valor={formatoValorMetrica(k, v)}
                    />
                  ))}
              </div>
            </div>
          )}
        </TabsContent>

        {/* PESTAÑA 3: RECOMENDAR FLOTA */}
        <TabsContent value="recomendar" className="space-y-5">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">
                Recomendador económico de flota
              </CardTitle>
              <CardDescription>
                Evalúa combinaciones de cosechadoras y carros tolva para{' '}
                <strong>{formatoHectareas(haRec)}</strong> con análisis de
                sensibilidad de precios.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form
                onSubmit={iniciarRecomendacion}
                className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4"
              >
                <div className="space-y-2">
                  <Label htmlFor="rec-largo">Largo (m)</Label>
                  <Input
                    id="rec-largo"
                    type="number"
                    min={limites?.lado_minimo_m ?? 100}
                    value={recLargo}
                    onChange={(e) => setRecLargo(Number(e.target.value))}
                    disabled={!conectado}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="rec-ancho">Ancho (m)</Label>
                  <Input
                    id="rec-ancho"
                    type="number"
                    min={limites?.lado_minimo_m ?? 100}
                    value={recAncho}
                    onChange={(e) => setRecAncho(Number(e.target.value))}
                    disabled={!conectado}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="rec-plazo">Plazo máximo (días, opcional)</Label>
                  <Input
                    id="rec-plazo"
                    type="number"
                    min={1}
                    max={limites?.plazo_dias_max ?? 30}
                    placeholder="Sin límite"
                    value={recPlazo}
                    onChange={(e) => setRecPlazo(e.target.value)}
                    disabled={!conectado}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="rec-modo">Modo de cobro</Label>
                  <Select
                    value={recModo}
                    onValueChange={(v) => setRecModo(v as 'hora' | 'dia' | 'ha')}
                    disabled={!conectado}
                  >
                    <SelectTrigger id="rec-modo">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="hora">Por hora</SelectItem>
                      <SelectItem value="dia">Por día</SelectItem>
                      <SelectItem value="ha">Por hectárea</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-2">
                  <Label htmlFor="rec-mcos">Máx. cosechadoras</Label>
                  <Input
                    id="rec-mcos"
                    type="number"
                    min={1}
                    max={limites?.max_cosechadoras ?? 6}
                    value={recMaxCos}
                    onChange={(e) => setRecMaxCos(Number(e.target.value))}
                    disabled={!conectado}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="rec-mcar">Máx. carros</Label>
                  <Input
                    id="rec-mcar"
                    type="number"
                    min={1}
                    max={limites?.max_carros ?? 8}
                    value={recMaxCarros}
                    onChange={(e) => setRecMaxCarros(Number(e.target.value))}
                    disabled={!conectado}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="rec-seeds">Semillas por flota</Label>
                  <Input
                    id="rec-seeds"
                    type="number"
                    min={1}
                    max={20}
                    value={recSeeds}
                    onChange={(e) => setRecSeeds(Number(e.target.value))}
                    disabled={!conectado}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="rec-cand">Máx. candidatas</Label>
                  <Input
                    id="rec-cand"
                    type="number"
                    min={2}
                    max={30}
                    value={recMaxCand}
                    onChange={(e) => setRecMaxCand(Number(e.target.value))}
                    disabled={!conectado}
                  />
                </div>

                <div className="sm:col-span-2 lg:col-span-4">
                  <Button
                    type="submit"
                    disabled={
                      !conectado ||
                      iniciandoRec ||
                      jobRec?.estado === 'corriendo' ||
                      jobRec?.estado === 'pendiente'
                    }
                  >
                    {iniciandoRec ||
                    jobRec?.estado === 'corriendo' ||
                    jobRec?.estado === 'pendiente' ? (
                      <Loader2 className="mr-2 size-4 animate-spin" />
                    ) : (
                      <Sparkles className="mr-2 size-4" />
                    )}
                    Calcular recomendación de flota
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>

          {jobRec &&
            (jobRec.estado === 'pendiente' || jobRec.estado === 'corriendo') && (
              <Card>
                <CardContent className="space-y-3 pt-5">
                  <div className="flex items-center justify-between text-sm">
                    <span className="font-medium">
                      Evaluando flotas candidatas…
                    </span>
                    <span className="font-mono text-xs text-muted-foreground">
                      {jobRec.avance
                        ? `${jobRec.avance.hechas} / ${jobRec.avance.total}`
                        : 'En cola'}
                    </span>
                  </div>
                  <Progress value={progresoRec} />
                </CardContent>
              </Card>
            )}

          {jobRec?.estado === 'error' && (
            <Alert variant="destructive">
              <AlertTriangle className="size-4" />
              <AlertTitle>Error en la recomendación</AlertTitle>
              <AlertDescription>{jobRec.error ?? 'Error desconocido.'}</AlertDescription>
            </Alert>
          )}

          {jobRec?.estado === 'terminada' && jobRec.resultado && (
            <div className="space-y-5">
              <Alert className="border-primary/40 bg-primary/5">
                <CheckCircle2 className="size-4 text-primary" />
                <AlertTitle>
                  Flota recomendada:{' '}
                  {jobRec.resultado.recomendada.cosechadoras} cosechadora(s) +{' '}
                  {jobRec.resultado.recomendada.carros} carro(s) tolva
                </AlertTitle>
                <AlertDescription>
                  Ganancia media estimada:{' '}
                  <strong>{formatoMXN(jobRec.resultado.mayor_ganancia)}</strong>
                  {jobRec.resultado.empate
                    ? ' (empate estadístico con otra configuración cercana).'
                    : '.'}
                </AlertDescription>
              </Alert>

              <div className="grid gap-5 lg:grid-cols-2">
                <Card className="overflow-hidden">
                  <CardHeader>
                    <CardTitle className="text-base">
                      Ranking de flotas evaluadas
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="overflow-x-auto">
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>Flota</TableHead>
                          <TableHead className="text-right">Ganancia media</TableHead>
                          <TableHead className="text-right">Costo cosecha</TableHead>
                          <TableHead className="text-right">Horas</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {jobRec.resultado.flotas.map((f, idx) => {
                          const esRec =
                            f.flota.cosechadoras ===
                              jobRec.resultado?.recomendada.cosechadoras &&
                            f.flota.carros ===
                              jobRec.resultado?.recomendada.carros
                          return (
                            <TableRow
                              key={idx}
                              className={esRec ? 'bg-primary/10 font-medium' : ''}
                            >
                              <TableCell className="flex items-center gap-2">
                                <span>
                                  {f.flota.cosechadoras}C + {f.flota.carros}T
                                </span>
                                {esRec && (
                                  <Badge className="text-[10px]">Recomendada</Badge>
                                )}
                              </TableCell>
                              <TableCell className="text-right font-mono text-xs">
                                {formatoMXN(f.ganancia_media)}
                                <span className="block text-[10px] text-muted-foreground">
                                  ± {formatoMXN(f.ganancia_ic95)}
                                </span>
                              </TableCell>
                              <TableCell className="text-right font-mono text-xs">
                                {formatoMXN(f.costo_cosecha_medio)}
                              </TableCell>
                              <TableCell className="text-right font-mono text-xs">
                                {formatoHoras(f.horas_medias)}
                              </TableCell>
                            </TableRow>
                          )
                        })}
                      </TableBody>
                    </Table>
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">
                      Ganancia vs. duración por flota
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <GraficaBarras
                      datos={datosFlotasGrafica}
                      claveCategoria="flota"
                      series={[
                        {
                          clave: 'ganancia',
                          etiqueta: 'Ganancia media (MXN)',
                          color: 'var(--chart-1)',
                        },
                      ]}
                      formatoY={(v) => formatoMXN(v)}
                    />
                  </CardContent>
                </Card>
              </div>

              {(jobRec.resultado.sensibilidad ?? []).length > 0 && (
                <Card className="overflow-hidden">
                  <CardHeader>
                    <CardTitle className="text-base">
                      Análisis de sensibilidad de precios
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="overflow-x-auto">
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>Variable</TableHead>
                          <TableHead className="text-right">Factor</TableHead>
                          <TableHead className="text-right">Valor</TableHead>
                          <TableHead>Flota óptima</TableHead>
                          <TableHead className="text-right">Estabilidad</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {jobRec.resultado.sensibilidad.map((s, idx) => (
                          <TableRow key={idx}>
                            <TableCell className="font-medium">{s.precio}</TableCell>
                            <TableCell className="text-right font-mono text-xs">
                              {formatoDecimal(s.factor, 2)}×
                            </TableCell>
                            <TableCell className="text-right font-mono text-xs">
                              {formatoDecimal(s.valor, 2)}
                            </TableCell>
                            <TableCell className="font-mono text-xs">
                              {s.recomendada.cosechadoras}C + {s.recomendada.carros}T
                            </TableCell>
                            <TableCell className="text-right">
                              <Badge variant={s.cambia ? 'destructive' : 'secondary'}>
                                {s.cambia ? 'Cambia flota' : 'Se mantiene'}
                              </Badge>
                            </TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </CardContent>
                </Card>
              )}
            </div>
          )}
        </TabsContent>
      </Tabs>
    </div>
  )
}
