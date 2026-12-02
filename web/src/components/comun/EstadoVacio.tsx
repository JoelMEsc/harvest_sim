import { Sprout, Terminal } from 'lucide-react'
import { Card, CardContent } from '@/components/ui/card'
import type { ReactNode } from 'react'

interface PropsEstadoVacio {
  titulo: string
  descripcion: string
  comando?: string
  accion?: ReactNode
}

export function EstadoVacio({
  titulo,
  descripcion,
  comando,
  accion,
}: PropsEstadoVacio) {
  return (
    <Card className="border-dashed">
      <CardContent className="flex flex-col items-center justify-center gap-3 py-12 text-center">
        <div className="flex size-12 items-center justify-center rounded-full bg-primary/10 text-primary">
          <Sprout className="size-6" />
        </div>
        <div className="max-w-md space-y-1">
          <h3 className="text-base font-semibold">{titulo}</h3>
          <p className="text-sm text-muted-foreground">{descripcion}</p>
        </div>
        {comando && (
          <div className="mt-1 flex items-center gap-2 rounded-md border bg-muted/60 px-3 py-1.5 font-mono text-xs text-foreground">
            <Terminal className="size-3.5 shrink-0 text-primary" />
            <code className="select-all">{comando}</code>
          </div>
        )}
        {accion && <div className="mt-2">{accion}</div>}
      </CardContent>
    </Card>
  )
}
