import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
  AlertTriangle,
  ArrowLeft,
  Loader2,
  Pause,
  Play,
  Plus,
  Radio,
  RefreshCw,
  Trash2,
  Users,
  Zap,
} from 'lucide-react'
import { toast } from 'sonner'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { ScrollArea } from '@/components/ui/scroll-area'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Slider } from '@/components/ui/slider'
import { Switch } from '@/components/ui/switch'
import { TarjetaKpi } from '@/components/comun/TarjetaKpi'
import { EstadoVacio } from '@/components/comun/EstadoVacio'
import { MapaCampo } from '@/components/mapa/MapaCampo'
import { GraficaLineas } from '@/components/graficas/GraficaLineas'
import { useServidorLocal } from '@/hooks/useServidorLocal'
import { useSesionEnVivo } from '@/hooks/useSesionEnVivo'
import { api, ErrorApi } from '@/lib/api'
import {
  etiquetaEstrategia,
  formatoEntero,
  formatoGrano,
  formatoHora,
  formatoRelojCampo,
} from '@/lib/formato'

const ESTRATEGIAS = [
  'base',
  'subasta',
  'anticipada',
  'anticipada_plus',
  'qlearning',
  'sarsa',
]

export function EnVivo() {
  const { sesion } = useParams<{ sesion?: string }>()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { conectado, estado: estadoServidor, base, reintentar } = useServidorLocal()

  // Formulario de nueva sesión
  const [escenario, setEscenario] = useState('')
  const [estrategia, setEstrategia] = useState('anticipada_plus')
  const [seed, setSeed] = useState(0)
  const [factor, setFactor] = useState(20)
  const [creando, setCreando] = useState(false)

  const { data: catalogo } = useQuery({
    queryKey: ['api-escenarios'],
    queryFn: () => api.escenarios(),
    enabled: conectado,
  })

  const { data: sesionesData, refetch: recargarSesiones } = useQuery({
    queryKey: ['api-sesiones'],
    queryFn: () => api.listarSesiones(),
    enabled: conectado && !sesion,
    refetchInterval: 4000,
  })

  const { estado, enviarComando } = useSesionEnVivo(sesion ?? null)

  const escenarioElegido =
    escenario ||
    catalogo?.escenarios.find((e) => e.recomendado)?.nombre ||
    catalogo?.escenarios[0]?.nombre ||
    'escenario_g_real'

  const crearSesion = async (e: React.FormEvent) => {
    e.preventDefault()
    setCreando(true)
    try {
      const resp = await api.crearSesion({
        escenario: escenarioElegido,
        estrategia,
        seed: Number(seed) || 0,
        factor: Number(factor) || 10,
      })
      toast.success(`Sesión ${resp.id} iniciada.`)
      await queryClient.invalidateQueries({ queryKey: ['api-sesiones'] })
      void navigate(`/en-vivo/${encodeURIComponent(resp.id)}`)
    } catch (err) {
      if (err instanceof ErrorApi && err.status === 429) {
        toast.error(
          'Hay demasiadas sesiones en vivo activas. Cierra alguna antes de crear otra.',
        )
      } else {
        toast.error(
          err instanceof Error ? err.message : 'No se pudo iniciar la sesión.',
        )
      }
    } finally {
      setCreando(false)
    }
  }

  const eliminarSesion = async (id: string) => {
    try {
      await api.eliminarSesion(id)
      toast.success(`Sesión ${id} finalizada.`)
      if (sesion === id) {
        void navigate('/en-vivo')
      } else {
        void recargarSesiones()
      }
    } catch (err) {
      toast.error(
        err instanceof Error ? err.message : 'No se pudo eliminar la sesión.',
      )
    }
  }

  // Vista 1: Lobby de sesiones (sin :sesion en URL)
  if (!sesion) {
    const sesionesActivas = sesionesData?.sesiones ?? []
    return (
      <div className="space-y-6">
        <div>
          <h2 className="text-2xl font-bold tracking-tight">Sesiones en vivo</h2>
          <p className="text-sm text-muted-foreground">
            Observa la simulación en tiempo real por WebSocket, cambia la
            velocidad o alterna la estrategia de coordinación sobre la marcha.
          </p>
        </div>

        {!conectado && (
          <Alert variant="destructive">
            <AlertTriangle className="size-4" />
            <AlertTitle>
              {estadoServidor === 'verificando'
                ? 'Buscando servidor local FastAPI…'
                : 'Servidor local apagado'}
            </AlertTitle>
            <AlertDescription className="space-y-2">
              <p>
                Las sesiones en vivo requieren el servidor FastAPI corriendo en{' '}
                <code className="font-mono text-xs">{base}</code>. Sin servidor
                local no es posible abrir nuevas sesiones por WebSocket.
              </p>
              <div className="flex flex-wrap items-center gap-2 pt-0.5">
                <code className="rounded bg-background/80 px-2 py-1 font-mono text-xs text-foreground">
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

        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <Plus className="size-4 text-primary" />
                Iniciar nueva sesión en vivo
              </CardTitle>
              <CardDescription>
                Crea una sesión compartida a la que también puede conectarse el
                bot de Telegram o Unity 3D.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={crearSesion} className="space-y-4">
                <div className="space-y-2">
                  <Label htmlFor="vivo-esc">Escenario</Label>
                  <Select
                    value={escenarioElegido}
                    onValueChange={setEscenario}
                    disabled={!conectado}
                  >
                    <SelectTrigger id="vivo-esc">
                      <SelectValue placeholder="Escenario" />
                    </SelectTrigger>
                    <SelectContent>
                      {(catalogo?.escenarios ?? []).length > 0 ? (
                        catalogo?.escenarios.map((e) => (
                          <SelectItem key={e.nombre} value={e.nombre}>
                            {e.titulo || e.nombre}
                          </SelectItem>
                        ))
                      ) : (
                        <SelectItem value="escenario_g_real">
                          escenario_g_real
                        </SelectItem>
                      )}
                    </SelectContent>
                  </Select>
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-2">
                    <Label htmlFor="vivo-est">Estrategia inicial</Label>
                    <Select
                      value={estrategia}
                      onValueChange={setEstrategia}
                      disabled={!conectado}
                    >
                      <SelectTrigger id="vivo-est">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {(catalogo?.estrategias ?? ESTRATEGIAS).map((est) => (
                          <SelectItem key={est} value={est}>
                            {etiquetaEstrategia(est)}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>

                  <div className="space-y-2">
                    <Label htmlFor="vivo-seed">Semilla</Label>
                    <Input
                      id="vivo-seed"
                      type="number"
                      min={0}
                      value={seed}
                      onChange={(e) => setSeed(Number(e.target.value))}
                      disabled={!conectado}
                    />
                  </div>
                </div>

                <div className="space-y-2">
                  <div className="flex justify-between text-xs">
                    <Label>Velocidad inicial</Label>
                    <span className="font-mono text-muted-foreground">
                      {factor}×
                    </span>
                  </div>
                  <Slider
                    value={[factor]}
                    min={1}
                    max={240}
                    step={1}
                    onValueChange={([v]) => setFactor(v ?? 10)}
                    disabled={!conectado}
                    aria-label="Factor de velocidad inicial"
                  />
                </div>

                <Button
                  type="submit"
                  className="w-full"
                  disabled={!conectado || creando}
                >
                  {creando ? (
                    <Loader2 className="mr-2 size-4 animate-spin" />
                  ) : (
                    <Radio className="mr-2 size-4" />
                  )}
                  Crear y conectar
                </Button>
              </form>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">
                Sesiones activas en el servidor
              </CardTitle>
              <CardDescription>
                Actualización automática cada 4 segundos.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {!conectado ? (
                <p className="py-8 text-center text-sm text-muted-foreground">
                  Conecta el servidor local para listar sesiones activas.
                </p>
              ) : sesionesActivas.length === 0 ? (
                <EstadoVacio
                  titulo="No hay sesiones activas"
                  descripcion="Inicia una nueva sesión desde el panel izquierdo o con el comando /en_vivo en Telegram."
                />
              ) : (
                <div className="space-y-2.5">
                  {sesionesActivas.map((s) => (
                    <div
                      key={s.id}
                      className="flex items-center justify-between gap-3 rounded-lg border p-3"
                    >
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <span className="truncate font-mono text-sm font-semibold">
                            {s.id}
                          </span>
                          <Badge
                            variant={
                              s.estado === 'corriendo' ? 'default' : 'secondary'
                            }
                            className="text-[10px]"
                          >
                            {s.estado}
                          </Badge>
                        </div>
                        <p className="mt-0.5 flex items-center gap-2 text-xs text-muted-foreground">
                          <span>{s.escenario}</span>
                          <span>·</span>
                          <span>Tick {formatoEntero(s.tick)}</span>
                          <span>·</span>
                          <span className="inline-flex items-center gap-1">
                            <Users className="size-3" /> {s.observadores}
                          </span>
                        </p>
                      </div>
                      <div className="flex items-center gap-1.5">
                        <Button asChild size="sm">
                          <Link to={`/en-vivo/${encodeURIComponent(s.id)}`}>
                            Unirse
                          </Link>
                        </Button>
                        <Button
                          size="icon"
                          variant="ghost"
                          onClick={() => void eliminarSesion(s.id)}
                          aria-label={`Cerrar sesión ${s.id}`}
                        >
                          <Trash2 className="size-4 text-muted-foreground" />
                        </Button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    )
  }

  // Vista 2: Sala en vivo conectada por WS
  const esRealVivo = (estado.mundo?.segundos_por_tick ?? 0) > 0
  const relojSeg =
    estado.mundo?.segundos_por_tick != null
      ? estado.tick * estado.mundo.segundos_por_tick
      : null
  const sinConexionWs =
    !estado.mundo &&
    (!conectado ||
      estado.conexion === 'error' ||
      estado.conexion === 'cerrada')

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-2">
          <Button
            asChild
            variant="ghost"
            size="icon"
            className="size-8"
            aria-label="Volver a sesiones en vivo"
          >
            <Link to="/en-vivo">
              <ArrowLeft className="size-4" />
            </Link>
          </Button>
          <div>
            <div className="flex items-center gap-2">
              <h2 className="font-mono text-lg font-bold tracking-tight">
                {sesion}
              </h2>
              <Badge
                variant={
                  estado.conexion === 'conectada'
                    ? 'default'
                    : estado.conexion === 'error'
                      ? 'destructive'
                      : 'secondary'
                }
              >
                {estado.terminada
                  ? 'Terminada'
                  : estado.conexion === 'conectada'
                    ? estado.pausada
                      ? 'Pausada'
                      : 'En vivo'
                    : estado.conexion}
              </Badge>
            </div>
            <p className="text-xs text-muted-foreground">
              {estado.escenarioActual || 'Esperando cabecera…'}
              {estado.estrategiaActual
                ? ` · Estrategia: ${etiquetaEstrategia(estado.estrategiaActual)}`
                : ''}
            </p>
          </div>
        </div>

        <Button
          variant="outline"
          size="sm"
          onClick={() => void eliminarSesion(sesion)}
        >
          <Trash2 className="mr-1.5 size-3.5" />
          Cerrar sesión
        </Button>
      </div>

      {estado.error && (
        <Alert variant="destructive">
          <AlertTriangle className="size-4" />
          <AlertTitle>Problema de conexión</AlertTitle>
          <AlertDescription>{estado.error}</AlertDescription>
        </Alert>
      )}

      {/* KPIs en vivo */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <TarjetaKpi
          titulo="Tick actual"
          valor={formatoEntero(estado.tick)}
          subtitulo={
            estado.ticksPorS > 0 ? `${Math.round(estado.ticksPorS)} ticks/s` : undefined
          }
          acento="primario"
        />
        <TarjetaKpi
          titulo="Reloj de campo"
          valor={relojSeg != null ? formatoRelojCampo(relojSeg) : '—'}
          subtitulo={
            estado.mundo?.segundos_por_tick
              ? `${estado.mundo.segundos_por_tick} s/tick`
              : 'Escala discreta'
          }
          acento="azul"
        />
        <TarjetaKpi
          titulo="Cosechado / Entregado"
          valor={`${formatoGrano(estado.cosechadoTotal, esRealVivo, true)} / ${formatoGrano(estado.entregadoTotal, esRealVivo, true)}`}
          subtitulo={esRealVivo ? 'Toneladas de maíz' : 'Unidades de grano'}
          acento="ambar"
        />
        <TarjetaKpi
          titulo="Ocio acumulado"
          valor={`${formatoEntero(estado.ocioAcumulado)} ticks`}
          subtitulo="Suma en cosechadoras"
          acento="neutro"
        />
      </div>

      {/* Mapa + Controles */}
      <div className="grid gap-5 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardContent className="pt-5">
            {estado.mundo ? (
              <MapaCampo
                mundo={estado.mundo}
                celdasCosechadas={estado.celdasCosechadas}
                agentes={estado.agentes}
                esReal={esRealVivo}
                alturaMax={480}
              />
            ) : sinConexionWs ? (
              <div className="py-8">
                <EstadoVacio
                  titulo="No se pudo conectar con la sesión en vivo"
                  descripcion={`No hay respuesta del servidor local (${base}) o la sesión "${sesion}" ya finalizó. Inicia FastAPI para transmitir en tiempo real.`}
                  comando="bash scripts/servidor.sh"
                  accion={
                    <div className="flex flex-wrap justify-center gap-2">
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => void reintentar()}
                      >
                        <RefreshCw className="mr-1.5 size-3.5" />
                        Reintentar
                      </Button>
                      <Button asChild size="sm">
                        <Link to="/en-vivo">Volver a sesiones en vivo</Link>
                      </Button>
                    </div>
                  }
                />
              </div>
            ) : (
              <div className="flex h-[380px] flex-col items-center justify-center gap-2 text-sm text-muted-foreground">
                <Loader2 className="size-6 animate-spin text-primary" />
                <span>Esperando cabecera del mundo desde WebSocket…</span>
              </div>
            )}
          </CardContent>
        </Card>

        <div className="space-y-4">
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-sm font-semibold">
                Controles en vivo
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex gap-2">
                <Button
                  className="flex-1"
                  disabled={estado.terminada}
                  onClick={() =>
                    void enviarComando(estado.pausada ? 'reanudar' : 'pausar')
                  }
                >
                  {estado.pausada ? (
                    <>
                      <Play className="mr-1.5 size-4" /> Reanudar
                    </>
                  ) : (
                    <>
                      <Pause className="mr-1.5 size-4" /> Pausar
                    </>
                  )}
                </Button>
              </div>

              <div className="space-y-2">
                <div className="flex items-center justify-between text-xs">
                  <Label>Velocidad</Label>
                  <span className="font-mono text-muted-foreground">
                    {estado.loMasRapido ? 'Máxima' : `${estado.factor}×`}
                  </span>
                </div>
                <Slider
                  value={[Math.min(240, Math.max(1, estado.factor))]}
                  min={1}
                  max={240}
                  step={1}
                  disabled={estado.terminada || estado.loMasRapido}
                  onValueCommit={([v]) =>
                    void enviarComando('velocidad', { factor: v ?? 10 })
                  }
                  aria-label="Factor de velocidad en vivo"
                />
              </div>

              <div className="flex items-center justify-between rounded-md border p-2.5">
                <div className="flex items-center gap-2 text-xs">
                  <Zap className="size-3.5 text-amber-500" />
                  <Label htmlFor="sw-rapido" className="cursor-pointer">
                    Lo más rápido
                  </Label>
                </div>
                <Switch
                  id="sw-rapido"
                  checked={estado.loMasRapido}
                  disabled={estado.terminada}
                  onCheckedChange={(checked) =>
                    void enviarComando('velocidad', {
                      factor: checked ? 0 : Math.max(1, estado.factor),
                      lo_mas_rapido: checked,
                    })
                  }
                />
              </div>

              <div className="space-y-2">
                <Label htmlFor="sel-est-vivo" className="text-xs">
                  Cambiar estrategia en caliente
                </Label>
                <Select
                  value={estado.estrategiaActual || undefined}
                  disabled={estado.terminada}
                  onValueChange={(nombre) =>
                    void enviarComando('estrategia', { nombre })
                  }
                >
                  <SelectTrigger id="sel-est-vivo">
                    <SelectValue placeholder="Seleccionar estrategia…" />
                  </SelectTrigger>
                  <SelectContent>
                    {ESTRATEGIAS.map((est) => (
                      <SelectItem key={est} value={est}>
                        {etiquetaEstrategia(est)}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-semibold">
                Registro de eventos ({estado.eventos.length})
              </CardTitle>
            </CardHeader>
            <CardContent>
              {estado.eventos.length === 0 ? (
                <p className="py-6 text-center text-xs text-muted-foreground">
                  Aquí aparecerán depósitos, restricciones y comandos aplicados.
                </p>
              ) : (
                <ScrollArea className="h-[220px] pr-2">
                  <div className="space-y-2">
                    {estado.eventos.map((ev) => (
                      <div
                        key={ev.id}
                        className="rounded-md border bg-muted/30 p-2 text-xs"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <Badge
                            variant={
                              ev.tipo === 'RESTRICCION'
                                ? 'destructive'
                                : ev.tipo === 'DEPOSITO'
                                  ? 'default'
                                  : 'secondary'
                            }
                            className="px-1.5 py-0 text-[10px]"
                          >
                            {ev.tipo}
                          </Badge>
                          <span className="font-mono text-[10px] text-muted-foreground">
                            t={ev.tick} · {formatoHora(ev.hora)}
                          </span>
                        </div>
                        <p className="mt-1 leading-snug">
                          {ev.agente ? (
                            <span className="font-mono font-semibold">
                              [{ev.agente}]{' '}
                            </span>
                          ) : null}
                          {ev.detalle}
                        </p>
                      </div>
                    ))}
                  </div>
                </ScrollArea>
              )}
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Mini gráficas que crecen */}
      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-semibold">
              Cosechado vs. entregado (en tiempo real)
            </CardTitle>
          </CardHeader>
          <CardContent>
            <GraficaLineas
              datos={estado.historia}
              claveX="tick"
              altura={200}
              series={[
                {
                  clave: 'cosechado',
                  etiqueta: 'Cosechado',
                  color: 'var(--chart-1)',
                },
                {
                  clave: 'entregado',
                  etiqueta: 'Entregado',
                  color: 'var(--chart-2)',
                },
              ]}
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-semibold">
              Ocio acumulado (en tiempo real)
            </CardTitle>
          </CardHeader>
          <CardContent>
            <GraficaLineas
              datos={estado.historia}
              claveX="tick"
              altura={200}
              series={[
                {
                  clave: 'ocio',
                  etiqueta: 'Ticks ociosos',
                  color: 'var(--chart-4)',
                },
              ]}
            />
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
