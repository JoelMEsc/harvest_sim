import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { cn } from '@/lib/utils'
import type { ReactNode } from 'react'

interface PropsTarjetaKpi {
  titulo: string
  valor: string
  subtitulo?: string
  icono?: ReactNode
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
  acento = 'primario',
  className,
}: PropsTarjetaKpi) {
  return (
    <Card className={cn('gap-2 py-4 shadow-xs', className)}>
      <CardHeader className="flex flex-row items-center justify-between space-y-0 px-5 pb-1">
        <CardTitle className="text-xs font-medium text-muted-foreground">
          {titulo}
        </CardTitle>
        {icono && (
          <div
            className={cn(
              'flex size-7 items-center justify-center rounded-md',
              CLASE_ACENTO[acento],
            )}
          >
            {icono}
          </div>
        )}
      </CardHeader>
      <CardContent className="px-5">
        <div className="text-2xl font-bold tracking-tight">{valor}</div>
        {subtitulo && (
          <p className="mt-1 truncate text-xs text-muted-foreground">{subtitulo}</p>
        )}
      </CardContent>
    </Card>
  )
}
