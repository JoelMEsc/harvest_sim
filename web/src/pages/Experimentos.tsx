import { Link } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import { ArrowRight, FlaskConical } from 'lucide-react'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import { EstadoVacio } from '@/components/comun/EstadoVacio'
import { listarExperimentos } from '@/lib/firestore'
import {
  etiquetaEstrategia,
  etiquetaMetrica,
  formatoEntero,
  formatoFecha,
} from '@/lib/formato'

export function Experimentos() {
  const { data: experimentos, isLoading } = useQuery({
    queryKey: ['experimentos'],
    queryFn: listarExperimentos,
  })

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold tracking-tight">Experimentos</h2>
        <p className="text-sm text-muted-foreground">
          Estudios estadísticos con múltiples semillas, intervalos de confianza
          (IC 95 %), comparaciones pareadas y barridos de parámetros.
        </p>
      </div>

      {isLoading ? (
        <div className="grid gap-4 md:grid-cols-2">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-44 rounded-xl" />
          ))}
        </div>
      ) : (experimentos ?? []).length === 0 ? (
        <EstadoVacio
          titulo="Aún no hay experimentos publicados"
          descripcion="Publica los resultados de tus estudios multi-semilla para consultar medias ± IC95 y veredictos estadísticos."
          comando="python tools/publicar_firestore.py --todo"
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {(experimentos ?? []).map((exp) => (
            <Link
              key={exp.nombre}
              to={`/experimentos/${encodeURIComponent(exp.nombre)}`}
              className="group block"
            >
              <Card className="h-full transition-colors group-hover:border-primary/50 group-hover:bg-accent/20">
                <CardHeader className="pb-2">
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <FlaskConical className="size-4 text-primary" />
                      <CardTitle className="text-base">{exp.nombre}</CardTitle>
                    </div>
                    <Badge variant="outline" className="text-[11px]">
                      {formatoEntero(exp.filas)} corridas
                    </Badge>
                  </div>
                  <CardDescription className="line-clamp-2 text-xs">
                    {exp.descripcion}
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-3 text-xs">
                  <div className="flex flex-wrap gap-1.5">
                    <Badge variant="secondary">
                      Métrica: {etiquetaMetrica(exp.metrica)}
                    </Badge>
                    {exp.referencia && (
                      <Badge variant="outline">
                        Ref: {etiquetaEstrategia(exp.referencia)}
                      </Badge>
                    )}
                    {Object.keys(exp.barrido ?? {}).length > 0 && (
                      <Badge variant="outline">Con barrido</Badge>
                    )}
                  </div>
                  <div className="flex items-center justify-between text-muted-foreground">
                    <span>{formatoFecha(exp.creado)}</span>
                    <span className="inline-flex items-center gap-1 font-medium text-primary">
                      Ver análisis <ArrowRight className="size-3.5" />
                    </span>
                  </div>
                </CardContent>
              </Card>
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}
