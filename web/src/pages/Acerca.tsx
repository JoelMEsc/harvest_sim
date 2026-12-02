import {
  ArrowRight,
  Bot,
  Box,
  Cpu,
  Database,
  Globe,
  Server,
  Users,
} from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'

const ESTRATEGIAS_DESC = [
  {
    clave: 'base',
    nombre: 'Base (reactiva)',
    resumen:
      'Las cosechadoras solicitan un carro tolva hasta que su tolva se llena. Sirve como línea base de comparación.',
  },
  {
    clave: 'subasta',
    nombre: 'Subasta',
    resumen:
      'Asigna carros tolva mediante pujas basadas en distancia, carga disponible y tiempo estimado de llegada.',
  },
  {
    clave: 'anticipada',
    nombre: 'Anticipada',
    resumen:
      'Despacha el carro antes de que la cosechadora alcance el 100 % de carga para reducir esperas en cabecera.',
  },
  {
    clave: 'anticipada_plus',
    nombre: 'Anticipada+',
    resumen:
      'Refina el despacho anticipado con balanceo entre cosechadoras, prioridad por saturación y enrutamiento mejorado.',
  },
  {
    clave: 'qlearning',
    nombre: 'Q-Learning',
    resumen:
      'Política de aprendizaje por refuerzo off-policy entrenada para minimizar el tiempo ocioso y la duración total.',
  },
  {
    clave: 'sarsa',
    nombre: 'SARSA',
    resumen:
      'Aprendizaje por refuerzo on-policy que aprende una política prudente considerando la exploración en campo.',
  },
]

const EQUIPO = [
  'Joel',
  'Oswaldo',
  'Carlos',
  'Emilio',
  'Ilan',
  'Mario',
  'Giovanni',
]

export function Acerca() {
  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold tracking-tight">
          Acerca de harvest_sim
        </h2>
        <p className="text-sm text-muted-foreground">
          Plataforma de simulación multiagente para optimizar la logística de
          cosecha de maíz entre cosechadoras, carros tolva y bodega.
        </p>
      </div>

      {/* Diagrama de arquitectura */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Arquitectura del sistema</CardTitle>
          <CardDescription>
            Flujo de datos desde el motor de simulación en Python hasta los
            clientes interactivos y de visualización.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid items-center gap-3 lg:grid-cols-[1fr_auto_1fr_auto_1fr]">
            {/* Capa 1: Simulador */}
            <div className="rounded-xl border bg-primary/5 p-4">
              <div className="flex items-center gap-2 font-semibold text-primary">
                <Cpu className="size-4" />
                <span>Simulador Python</span>
              </div>
              <p className="mt-1.5 text-xs text-muted-foreground">
                Entorno discreto en cuadrícula, agentes (cosechadoras y carros
                tolva), métricas, economía agrícola y recomendador de flota.
              </p>
            </div>

            <div className="flex justify-center text-muted-foreground">
              <ArrowRight className="size-5 rotate-90 lg:rotate-0" />
            </div>

            {/* Capa 2: Servicios */}
            <div className="space-y-3">
              <div className="rounded-xl border bg-card p-3.5">
                <div className="flex items-center gap-2 text-sm font-semibold">
                  <Server className="size-4 text-sky-600 dark:text-sky-400" />
                  <span>API FastAPI + WebSocket</span>
                </div>
                <p className="mt-1 text-xs text-muted-foreground">
                  Corridas locales, sesiones en vivo, comandos y publicación.
                </p>
              </div>
              <div className="rounded-xl border bg-card p-3.5">
                <div className="flex items-center gap-2 text-sm font-semibold">
                  <Database className="size-4 text-amber-600 dark:text-amber-400" />
                  <span>Cloud Firestore</span>
                </div>
                <p className="mt-1 text-xs text-muted-foreground">
                  Catálogo de corridas, replays por trozos, experimentos y feed
                  de actividad.
                </p>
              </div>
            </div>

            <div className="flex justify-center text-muted-foreground">
              <ArrowRight className="size-5 rotate-90 lg:rotate-0" />
            </div>

            {/* Capa 3: Clientes */}
            <div className="space-y-2.5">
              <div className="flex items-center gap-2.5 rounded-xl border bg-card p-3">
                <Globe className="size-4 shrink-0 text-primary" />
                <div>
                  <p className="text-sm font-semibold">Dashboard web</p>
                  <p className="text-xs text-muted-foreground">
                    React + Tailwind + Recharts + Canvas 2D
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2.5 rounded-xl border bg-card p-3">
                <Box className="size-4 shrink-0 text-amber-600 dark:text-amber-400" />
                <div>
                  <p className="text-sm font-semibold">Visualizador Unity 3D</p>
                  <p className="text-xs text-muted-foreground">
                    Representación tridimensional de la cosecha
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2.5 rounded-xl border bg-card p-3">
                <Bot className="size-4 shrink-0 text-sky-600 dark:text-sky-400" />
                <div>
                  <p className="text-sm font-semibold">Bot de Telegram</p>
                  <p className="text-xs text-muted-foreground">
                    Control remoto y alertas en tiempo real
                  </p>
                </div>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Estrategias */}
      <div className="space-y-3">
        <h3 className="text-base font-semibold tracking-tight">
          Estrategias de coordinación
        </h3>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {ESTRATEGIAS_DESC.map((est) => (
            <Card key={est.clave} className="gap-2 py-4">
              <CardHeader className="px-5 pb-1">
                <div className="flex items-center justify-between gap-2">
                  <CardTitle className="text-sm font-semibold">
                    {est.nombre}
                  </CardTitle>
                  <Badge variant="outline" className="font-mono text-[10px]">
                    {est.clave}
                  </Badge>
                </div>
              </CardHeader>
              <CardContent className="px-5 text-xs leading-relaxed text-muted-foreground">
                {est.resumen}
              </CardContent>
            </Card>
          ))}
        </div>
      </div>

      {/* Créditos del equipo */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <Users className="size-4 text-primary" />
            Equipo de desarrollo
          </CardTitle>
          <CardDescription>
            Proyecto colaborativo de simulación multiagente agrícola — harvest_sim.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-2">
          {EQUIPO.map((nombre) => (
            <Badge
              key={nombre}
              variant="secondary"
              className="px-3 py-1 text-sm font-medium"
            >
              {nombre}
            </Badge>
          ))}
        </CardContent>
      </Card>
    </div>
  )
}
