import { useMemo } from 'react'
import { Link, useParams } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import { ArrowLeft } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { Skeleton } from '@/components/ui/skeleton'
import { EstadoVacio } from '@/components/comun/EstadoVacio'
import { GraficaBarras } from '@/components/graficas/GraficaBarras'
import { GraficaLineas } from '@/components/graficas/GraficaLineas'
import { obtenerExperimento } from '@/lib/firestore'
import {
  etiquetaEstrategia,
  etiquetaMetrica,
  formatoDecimal,
  formatoEntero,
  formatoFecha,
} from '@/lib/formato'

function badgeVeredicto(veredicto: string) {
  const v = veredicto.toLowerCase()
  if (v === 'mejora') {
    return (
      <Badge className="bg-emerald-600 text-white hover:bg-emerald-600">
        Mejora
      </Badge>
    )
  }
  if (v === 'empeora') {
    return <Badge variant="destructive">Empeora</Badge>
  }
  if (v === 'igual') {
    return <Badge variant="secondary">Igual</Badge>
  }
  return (
    <Badge
      variant="outline"
      className="border-amber-500/40 bg-amber-500/10 text-amber-800 dark:text-amber-300"
    >
      No concluyente
    </Badge>
  )
}

export function ExperimentoDetalle() {
  const { nombre } = useParams<{ nombre: string }>()
  const { data: exp, isLoading } = useQuery({
    queryKey: ['experimento', nombre],
    queryFn: () => obtenerExperimento(nombre ?? ''),
    enabled: Boolean(nombre),
  })

  const datosBarras = useMemo(() => {
    if (!exp) return []
    const colMedia = `${exp.metrica}_media`
    const colIc = `${exp.metrica}_ic95`
    // Agrupar por estrategia (promedio si hay varias filas)
    const mapa = new Map<string, { suma: number; ic: number; n: number }>()
    for (const fila of exp.resumen ?? []) {
      const est = String(fila.estrategia ?? '—')
      const media = Number(fila[colMedia] ?? 0)
      const ic = Number(fila[colIc] ?? 0)
      const prev = mapa.get(est) ?? { suma: 0, ic: 0, n: 0 }
      mapa.set(est, { suma: prev.suma + media, ic: prev.ic + ic, n: prev.n + 1 })
    }
    return Array.from(mapa.entries()).map(([est, acc]) => ({
      estrategia: etiquetaEstrategia(est),
      media: Number((acc.suma / acc.n).toFixed(2)),
      ic95: Number((acc.ic / acc.n).toFixed(2)),
    }))
  }, [exp])

  const paramBarrido = useMemo(() => {
    if (!exp?.barrido) return null
    const claves = Object.keys(exp.barrido)
    return claves.length > 0 ? claves[0] : null
  }, [exp])

  const datosSensibilidad = useMemo(() => {
    if (!exp || !paramBarrido) return []
    const colMedia = `${exp.metrica}_media`
    return (exp.resumen ?? [])
      .filter((f) => f[paramBarrido] != null)
      .map((f) => ({
        param: String(f[paramBarrido]),
        paramNum: Number(f[paramBarrido]),
        media: Number(f[colMedia] ?? 0),
        estrategia: String(f.estrategia ?? ''),
      }))
      .sort((a, b) =>
        Number.isFinite(a.paramNum) && Number.isFinite(b.paramNum)
          ? a.paramNum - b.paramNum
          : a.param.localeCompare(b.param),
      )
  }, [exp, paramBarrido])

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-10 w-80" />
        <Skeleton className="h-80 w-full rounded-xl" />
      </div>
    )
  }

  if (!exp) {
    return (
      <EstadoVacio
        titulo="Experimento no encontrado"
        descripcion={`No se encontró el estudio "${nombre ?? ''}" en Firestore.`}
        accion={
          <Button asChild variant="outline" size="sm">
            <Link to="/experimentos">Volver a Experimentos</Link>
          </Button>
        }
      />
    )
  }

  return (
    <div className="space-y-6">
      <div className="space-y-1">
        <div className="flex items-center gap-2">
          <Button
            asChild
            variant="ghost"
            size="icon"
            className="size-8"
            aria-label="Volver a experimentos"
          >
            <Link to="/experimentos">
              <ArrowLeft className="size-4" />
            </Link>
          </Button>
          <h2 className="text-xl font-bold tracking-tight sm:text-2xl">
            {exp.nombre}
          </h2>
        </div>
        <p className="pl-10 text-sm text-muted-foreground">{exp.descripcion}</p>
        <div className="flex flex-wrap items-center gap-2 pl-10 pt-1 text-xs text-muted-foreground">
          <Badge variant="secondary">
            Métrica: {etiquetaMetrica(exp.metrica)}
          </Badge>
          {exp.referencia && (
            <Badge variant="outline">
              Referencia: {etiquetaEstrategia(exp.referencia)}
            </Badge>
          )}
          <span>{formatoEntero(exp.filas)} corridas totales</span>
          <span>·</span>
          <span>{formatoFecha(exp.creado)}</span>
        </div>
      </div>

      {/* Media ± IC95 */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">
            Media ± IC 95 % por estrategia ({etiquetaMetrica(exp.metrica)})
          </CardTitle>
          <CardDescription>
            Las barras de error muestran el intervalo de confianza al 95 %.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <GraficaBarras
            datos={datosBarras}
            claveCategoria="estrategia"
            altura={300}
            series={[
              {
                clave: 'media',
                etiqueta: etiquetaMetrica(exp.metrica),
                color: 'var(--chart-1)',
                claveError: 'ic95',
              },
            ]}
          />
        </CardContent>
      </Card>

      {/* Tabla de comparación pareada */}
      {(exp.comparacion ?? []).length > 0 && (
        <Card className="overflow-hidden">
          <CardHeader>
            <CardTitle className="text-base">
              Comparación pareada contra referencia (
              {exp.referencia ? etiquetaEstrategia(exp.referencia) : 'base'})
            </CardTitle>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Estrategia</TableHead>
                  <TableHead>Métrica</TableHead>
                  <TableHead className="text-right">Diferencia media</TableHead>
                  <TableHead className="text-right">± IC 95 %</TableHead>
                  <TableHead className="text-right">Veredicto</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {exp.comparacion.map((fila, idx) => {
                  const diff = Number(fila.diferencia_media ?? 0)
                  const ic = Number(fila.ic95 ?? 0)
                  return (
                    <TableRow key={idx}>
                      <TableCell className="font-medium">
                        {etiquetaEstrategia(String(fila.estrategia ?? '—'))}
                      </TableCell>
                      <TableCell className="text-xs text-muted-foreground">
                        {etiquetaMetrica(String(fila.metrica ?? exp.metrica))}
                      </TableCell>
                      <TableCell className="text-right font-mono text-xs">
                        {diff > 0 ? `+${formatoDecimal(diff, 1)}` : formatoDecimal(diff, 1)}
                      </TableCell>
                      <TableCell className="text-right font-mono text-xs text-muted-foreground">
                        ± {formatoDecimal(ic, 1)}
                      </TableCell>
                      <TableCell className="text-right">
                        {badgeVeredicto(String(fila.veredicto ?? 'no concluyente'))}
                      </TableCell>
                    </TableRow>
                  )
                })}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      )}

      {/* Sensibilidad si hay barrido */}
      {paramBarrido && datosSensibilidad.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">
              Sensibilidad respecto a{' '}
              <code className="font-mono text-sm">{paramBarrido}</code>
            </CardTitle>
            <CardDescription>
              Variación de {etiquetaMetrica(exp.metrica)} a lo largo del barrido
              de parámetros.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <GraficaLineas
              datos={datosSensibilidad}
              claveX="param"
              altura={260}
              series={[
                {
                  clave: 'media',
                  etiqueta: etiquetaMetrica(exp.metrica),
                  color: 'var(--chart-2)',
                },
              ]}
            />
          </CardContent>
        </Card>
      )}
    </div>
  )
}
