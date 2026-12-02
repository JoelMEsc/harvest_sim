import { useState } from 'react'
import { useLocation } from 'react-router'
import { RefreshCw, Server, ServerOff, Settings2 } from 'lucide-react'
import { SidebarTrigger } from '@/components/ui/sidebar'
import { Separator } from '@/components/ui/separator'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog'
import { ToggleTema } from '@/components/layout/ToggleTema'
import { useServidorLocal } from '@/hooks/useServidorLocal'
import { USAR_MUESTRAS } from '@/lib/firestore'

function tituloRuta(pathname: string): string {
  if (pathname === '/') return 'Resumen general'
  if (pathname === '/corridas') return 'Corridas registradas'
  if (pathname.startsWith('/corridas/')) return 'Detalle de corrida'
  if (pathname.startsWith('/comparar')) return 'Comparación de corridas'
  if (pathname === '/experimentos') return 'Experimentos y barridos'
  if (pathname.startsWith('/experimentos/')) return 'Detalle de experimento'
  if (pathname.startsWith('/simulador')) return 'Simulador interactivo'
  if (pathname.startsWith('/en-vivo')) return 'Sesión en vivo'
  if (pathname.startsWith('/telegram')) return 'Integración con Telegram'
  if (pathname.startsWith('/acerca')) return 'Acerca del proyecto'
  return 'harvest_sim'
}

export function Encabezado() {
  const { pathname } = useLocation()
  const { base, estado, salud, cambiarBase, reintentar } = useServidorLocal()
  const [abierto, setAbierto] = useState(false)
  const [urlInput, setUrlInput] = useState(base)

  const abrirConfig = (nextOpen: boolean) => {
    setAbierto(nextOpen)
    if (nextOpen) setUrlInput(base)
  }

  const guardarUrl = (e: React.FormEvent) => {
    e.preventDefault()
    cambiarBase(urlInput)
    setAbierto(false)
  }

  const conectado = estado === 'conectado'
  const verificando = estado === 'verificando'

  return (
    <header className="sticky top-0 z-20 flex h-14 shrink-0 items-center justify-between gap-3 border-b bg-background/85 px-4 backdrop-blur-md">
      <div className="flex min-w-0 items-center gap-2">
        <SidebarTrigger aria-label="Alternar menú lateral" />
        <Separator orientation="vertical" className="mr-1 h-4" />
        <h1 className="truncate text-sm font-semibold tracking-tight sm:text-base">
          {tituloRuta(pathname)}
        </h1>
        {USAR_MUESTRAS && (
          <Badge
            variant="secondary"
            className="hidden border border-amber-500/30 bg-amber-500/15 text-amber-800 sm:inline-flex dark:text-amber-300"
          >
            Modo muestra
          </Badge>
        )}
      </div>

      <div className="flex items-center gap-2">
        <Dialog open={abierto} onOpenChange={abrirConfig}>
          <DialogTrigger asChild>
            <Button
              variant="outline"
              size="sm"
              className="gap-2 text-xs font-normal"
              aria-label="Estado y configuración del servidor local"
            >
              <span
                className={`size-2 rounded-full ${
                  conectado
                    ? 'bg-emerald-500 shadow-[0_0_8px_rgba(16,185,129,0.7)]'
                    : verificando
                      ? 'animate-pulse bg-amber-500'
                      : 'bg-rose-500/80'
                }`}
              />
              {conectado ? (
                <Server className="hidden size-3.5 text-emerald-600 sm:inline dark:text-emerald-400" />
              ) : (
                <ServerOff className="hidden size-3.5 text-muted-foreground sm:inline" />
              )}
              <span className="hidden md:inline">
                {conectado
                  ? 'Servidor local conectado'
                  : verificando
                    ? 'Verificando servidor…'
                    : 'Servidor local apagado'}
              </span>
              <span className="md:hidden">
                {conectado ? 'Local OK' : verificando ? '…' : 'Sin servidor'}
              </span>
              <Settings2 className="size-3.5 text-muted-foreground" />
            </Button>
          </DialogTrigger>
          <DialogContent className="sm:max-w-md">
            <DialogHeader>
              <DialogTitle>Servidor local FastAPI</DialogTitle>
              <DialogDescription>
                Configura la dirección del servidor Python que ejecuta simulaciones,
                recomendaciones de flota y sesiones en vivo.
              </DialogDescription>
            </DialogHeader>

            <form onSubmit={guardarUrl} className="space-y-4">
              <div className="rounded-lg border bg-muted/40 p-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-medium">Estado actual</span>
                  <Badge variant={conectado ? 'default' : 'secondary'}>
                    {conectado
                      ? 'Conectado'
                      : verificando
                        ? 'Verificando'
                        : 'Apagado'}
                  </Badge>
                </div>
                {salud && (
                  <p className="mt-1.5 text-muted-foreground">
                    Esquema: <code className="font-mono">{salud.schema_version ?? '—'}</code>
                    {salud.simulador ? ` · Simulador: ${salud.simulador}` : ''}
                  </p>
                )}
                {!conectado && (
                  <p className="mt-1.5 text-muted-foreground">
                    Inicia el servidor desde la raíz del repositorio con{' '}
                    <code className="rounded bg-muted px-1 py-0.5 font-mono">
                      bash scripts/servidor.sh
                    </code>
                    .
                  </p>
                )}
              </div>

              <div className="space-y-2">
                <Label htmlFor="api-base-url">URL base del servidor</Label>
                <Input
                  id="api-base-url"
                  type="url"
                  value={urlInput}
                  onChange={(e) => setUrlInput(e.target.value)}
                  placeholder="http://127.0.0.1:8000"
                />
              </div>

              <DialogFooter className="gap-2 sm:justify-between">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => void reintentar()}
                >
                  <RefreshCw className="mr-1.5 size-3.5" />
                  Probar ahora
                </Button>
                <div className="flex gap-2">
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => setUrlInput('http://127.0.0.1:8000')}
                  >
                    Restablecer
                  </Button>
                  <Button type="submit" size="sm">
                    Guardar URL
                  </Button>
                </div>
              </DialogFooter>
            </form>
          </DialogContent>
        </Dialog>

        <ToggleTema />
      </div>
    </header>
  )
}
