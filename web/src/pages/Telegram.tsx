import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router'
import { ArrowRight, Bot, KeyRound, Send, Terminal } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { ScrollArea } from '@/components/ui/scroll-area'
import {
  ToggleGroup,
  ToggleGroupItem,
} from '@/components/ui/toggle-group'
import { EstadoVacio } from '@/components/comun/EstadoVacio'
import { suscribirActividad } from '@/lib/firestore'
import { formatoFecha, formatoTiempoRelativo } from '@/lib/formato'
import type { Actividad } from '@/types/datos'

interface ComandoBot {
  comando: string
  descripcion: string
  ejemplo: string
}

const COMANDOS_BOT: ComandoBot[] = [
  {
    comando: '/estado',
    descripcion: 'Consulta la salud del servidor local, sesiones activas y último resumen.',
    ejemplo: '/estado',
  },
  {
    comando: '/escenarios',
    descripcion: 'Lista los escenarios disponibles y las estrategias de coordinación.',
    ejemplo: '/escenarios',
  },
  {
    comando: '/correr <escenario> [estrategia] [seed]',
    descripcion: 'Ejecuta una simulación, publica el resultado y responde con el enlace directo.',
    ejemplo: '/correr escenario_g_real anticipada_plus 0',
  },
  {
    comando: '/campo <largo_m> <ancho_m> [cosechadoras] [carros]',
    descripcion: 'Simula y costea un campo personalizado con las dimensiones indicadas.',
    ejemplo: '/campo 800 500 2 2',
  },
  {
    comando: '/recomendar <largo_m> <ancho_m> [plazo_dias]',
    descripcion: 'Lanza el recomendador económico de flota y reporta la combinación óptima.',
    ejemplo: '/recomendar 912 624 2',
  },
  {
    comando: '/en_vivo <escenario>',
    descripcion: 'Abre una sesión en vivo en FastAPI y devuelve el enlace /en-vivo/:sesion.',
    ejemplo: '/en_vivo escenario_g_real',
  },
  {
    comando: '/ayuda',
    descripcion: 'Muestra la referencia rápida de comandos y parámetros opcionales.',
    ejemplo: '/ayuda',
  },
]

export function Telegram() {
  const [actividad, setActividad] = useState<Actividad[]>([])
  const [origenFiltro, setOrigenFiltro] = useState<string>('todos')

  useEffect(() => {
    const unsub = suscribirActividad(50, (items) => setActividad(items))
    return () => unsub()
  }, [])

  const filtrada = useMemo(() => {
    if (origenFiltro === 'todos') return actividad
    return actividad.filter((a) => a.origen === origenFiltro)
  }, [actividad, origenFiltro])

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold tracking-tight">
          Integración con Bot de Telegram
        </h2>
        <p className="text-sm text-muted-foreground">
          Dispara corridas, recomendaciones y sesiones en vivo desde Telegram y
          sigue cada evento en tiempo real desde este panel.
        </p>
      </div>

      {/* Feed en tiempo real */}
      <Card>
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle className="flex items-center gap-2 text-base">
              <Send className="size-4 text-primary" />
              Feed de actividad en tiempo real
            </CardTitle>
            <CardDescription>
              Suscripción en vivo a la colección{' '}
              <code className="font-mono">actividad</code> de Firestore. Los
              eventos del bot se resaltan en color primario.
            </CardDescription>
          </div>
          <ToggleGroup
            type="single"
            value={origenFiltro}
            onValueChange={(v) => {
              if (v) setOrigenFiltro(v)
            }}
            variant="outline"
            size="sm"
            aria-label="Filtrar actividad por origen"
          >
            <ToggleGroupItem value="todos">Todos</ToggleGroupItem>
            <ToggleGroupItem value="bot">Bot</ToggleGroupItem>
            <ToggleGroupItem value="servidor">Servidor</ToggleGroupItem>
            <ToggleGroupItem value="publicador">Publicador</ToggleGroupItem>
            <ToggleGroupItem value="dashboard">Dashboard</ToggleGroupItem>
          </ToggleGroup>
        </CardHeader>
        <CardContent>
          {filtrada.length === 0 ? (
            <EstadoVacio
              titulo="Sin actividad registrada para este filtro"
              descripcion="Cuando el bot de Telegram o el publicador registren eventos aparecerán aquí instantáneamente."
            />
          ) : (
            <ScrollArea className="h-[340px] pr-3">
              <div className="space-y-2.5">
                {filtrada.map((item) => {
                  const esBot = item.origen === 'bot'
                  return (
                    <div
                      key={item.id}
                      className={`rounded-lg border p-3 text-sm transition-colors ${
                        esBot
                          ? 'border-primary/40 bg-primary/5'
                          : 'bg-card'
                      }`}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <Badge variant={esBot ? 'default' : 'secondary'}>
                            {esBot && <Bot className="mr-1 size-3" />}
                            {item.origen}
                          </Badge>
                          <Badge variant="outline" className="text-[11px]">
                            {item.tipo}
                          </Badge>
                        </div>
                        <span
                          className="text-xs text-muted-foreground"
                          title={formatoFecha(item.creado)}
                        >
                          {formatoTiempoRelativo(item.creado)}
                        </span>
                      </div>
                      <p className="mt-1.5 text-sm">{item.mensaje}</p>
                      {item.enlace && (
                        <Link
                          to={item.enlace}
                          className="mt-2 inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
                        >
                          Abrir {item.enlace} <ArrowRight className="size-3" />
                        </Link>
                      )}
                    </div>
                  )
                })}
              </div>
            </ScrollArea>
          )}
        </CardContent>
      </Card>

      {/* Comandos del bot */}
      <div className="space-y-3">
        <h3 className="text-base font-semibold tracking-tight">
          Comandos disponibles en el bot
        </h3>
        <div className="grid gap-3 md:grid-cols-2">
          {COMANDOS_BOT.map((cmd) => (
            <Card key={cmd.comando} className="gap-2 py-4">
              <CardHeader className="px-5 pb-1">
                <CardTitle className="flex items-center gap-2 font-mono text-sm text-primary">
                  <Terminal className="size-4 shrink-0" />
                  <span className="break-all">{cmd.comando}</span>
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 px-5 text-xs">
                <p className="text-muted-foreground">{cmd.descripcion}</p>
                <div className="rounded bg-muted/60 px-2.5 py-1.5 font-mono text-[11px]">
                  {cmd.ejemplo}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>

      {/* Cómo registra eventos el bot */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <KeyRound className="size-4 text-primary" />
            Cómo registra eventos el bot y enlaces profundos
          </CardTitle>
          <CardDescription>
            Contrato de integración entre el bot de Telegram, la API FastAPI y
            este dashboard.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3 text-sm text-muted-foreground">
          <p>
            Cada vez que un usuario ejecuta un comando, el bot registra el
            evento mediante una petición{' '}
            <code className="rounded bg-muted px-1.5 py-0.5 font-mono text-xs text-foreground">
              POST /api/actividad
            </code>{' '}
            incluyendo la cabecera de autenticación{' '}
            <code className="rounded bg-muted px-1.5 py-0.5 font-mono text-xs text-foreground">
              X-Harvest-Token
            </code>
            . El servidor valida el token y escribe el documento en Firestore
            para que el dashboard lo refleje al instante.
          </p>
          <pre className="overflow-x-auto rounded-lg border bg-muted/50 p-3 font-mono text-xs text-foreground">
{`POST /api/actividad
X-Harvest-Token: <token-compartido>
Content-Type: application/json

{
  "tipo": "bot_comando",
  "origen": "bot",
  "mensaje": "Corrida escenario_g_real lista (anticipada_plus)",
  "enlace": "/corridas/escenario_g_real__anticipada_plus__s0",
  "datos": { "escenario": "escenario_g_real", "estrategia": "anticipada_plus" }
}`}
          </pre>
          <p>
            Los enlaces profundos compatibles son{' '}
            <code className="rounded bg-muted px-1 py-0.5 font-mono text-xs text-foreground">
              /corridas/:id
            </code>{' '}
            para corridas publicadas y{' '}
            <code className="rounded bg-muted px-1 py-0.5 font-mono text-xs text-foreground">
              /en-vivo/:sesion
            </code>{' '}
            para observar una sesión activa en tiempo real.
          </p>
        </CardContent>
      </Card>
    </div>
  )
}
