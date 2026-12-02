import { Info } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from '@/components/ui/tooltip'
import { cn } from '@/lib/utils'
import type { ReactNode } from 'react'

interface PropsTarjetaKpi {
  titulo: string
  valor: string
  subtitulo?: string
  icono?: ReactNode
  tooltip?: string
  acento?: 'primario' | 'ambar' | 'azul' | 'neutro'
  className?: string
}

const CLASE_ACENTO: Record<NonNullable<PropsTarjetaKpi['acento']>, string> = {
  primario: 'text-primary bg-primary/10',
  ambar: 'text-amber-700 bg-amber-500/15 dark:text-amber-300',
  azul: 'text-sky-700 bg-sky-500/15 dark:text-sky-300',
  neutro: 'text-muted-foreground bg-muted',
}

export function TarjetaKpi({
  titulo,
  valor,
  subtitulo,
  icono,
  tooltip,
  acento = 'primario',
  className,
}: PropsTarjetaKpi) {
  const tarjeta = (
    <Card
      className={cn(
        'gap-2 py-4 shadow-xs',
        tooltip && 'transition-colors hover:border-primary/40',
        className,
      )}
    >
      <CardHeader className="flex flex-row items-center justify-between gap-2 space-y-0 px-5 pb-1">
        <CardTitle className="flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
          <span>{titulo}</span>
          {tooltip && !icono && (
            <Info className="size-3 shrink-0 opacity-60" aria-hidden="true" />
          )}
        </CardTitle>
        {icono && (
          <div
            className={cn(
              'flex size-7 shrink-0 items-center justify-center rounded-md',
              CLASE_ACENTO[acento],
            )}
          >
            {icono}
          </div>
        )}
      </CardHeader>
      <CardContent className="px-5">
        <div className="text-xl font-bold tracking-tight sm:text-2xl">
          {valor}
        </div>
        {subtitulo && (
          <p className="mt-1 truncate text-xs text-muted-foreground">
            {subtitulo}
          </p>
        )}
      </CardContent>
    </Card>
  )

  if (!tooltip) return tarjeta

  return (
    <Tooltip>
      <TooltipTrigger asChild>{tarjeta}</TooltipTrigger>
      <TooltipContent className="max-w-xs text-xs leading-snug">
        {tooltip}
      </TooltipContent>
    </Tooltip>
  )
}
