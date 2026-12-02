import { useMemo, useState } from 'react'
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
  Select,
  SelectContent,
  SelectItem,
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
import { Skeleton } from '@/components/ui/skeleton'
import { EstadoVacio } from '@/components/comun/EstadoVacio'
import {
  GraficaBarras,
  type SerieBarra,
} from '@/components/graficas/GraficaBarras'
import {
  GraficaLineas,
  type SerieLinea,
} from '@/components/graficas/GraficaLineas'
import { obtenerExperimento } from '@/lib/firestore'
import {
  etiquetaEstrategia,
  etiquetaMetrica,
  formatoDecimal,
  formatoEntero,
  formatoFecha,
  formatoPorcentaje,
  formatoValorMetrica,
} from '@/lib/formato'

const PALETA_SERIES = [
  'var(--chart-1)',
  'var(--chart-2)',
  'var(--chart-3)',
  'var(--chart-4)',
  'var(--chart-5)',
  '#7c3aed',
  '#0d9488',
  '#e11d48',
]

function leerNumero(v: unknown): number | null {
  if (typeof v === 'number' && Number.isFinite(v)) return v
  if (typeof v === 'string' && v.trim() !== '') {
    const n = Number(v)
    if (Number.isFinite(n)) return n
  }
  return null
}

function formatoValorParam(v: unknown): string {
  if (v === true || v === 'True' || v === 'true') return 'Sí'
  if (v === false || v === 'False' || v === 'false') return 'No'
  if (v == null || v === '') return '—'
  return String(v)
}

function claveSegura(texto: string): string {
  return texto.replace(/[^a-zA-Z0-9_-]/g, '_')
}

function badgeVeredicto(veredicto: string) {
  const v = veredicto.trim().toLowerCase()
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
  if (v === 'informativa') {
    return (
      <Badge
        variant="outline"
        className="border-sky-500/40 bg-sky-500/10 text-sky-800 dark:text-sky-300"
      >
        Informativa
      </Badge>
    )
  }
  if (v === 'sin datos') {
    return (
      <Badge variant="outline" className="text-muted-foreground">
        Sin datos
      </Badge>
    )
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
  const [metricaSel, setMetricaSel] = useState<string>('')
  const [escenarioSel, setEscenarioSel] = useState<string>('')
  const [paramSel, setParamSel] = useState<string>('')
  const [metricaCompSel, setMetricaCompSel] = useState<string>('')

  const { data: exp, isLoading } = useQuery({
    queryKey: ['experimento', nombre],
    queryFn: () => obtenerExperimento(nombre ?? ''),
    enabled: Boolean(nombre),
  })

  // Métricas disponibles en `resumen` (columnas `<metrica>_media`)
  const metricasDisponibles = useMemo(() => {
    const set = new Set<string>()
    if (exp?.metrica) set.add(exp.metrica)
    for (const fila of exp?.resumen ?? []) {
      for (const col of Object.keys(fila)) {
        if (col.endsWith('_media')) {
          set.add(col.slice(0, -'_media'.length))
        }
      }
    }
    return Array.from(set)
  }, [exp])

  const metricaActiva =
    metricaSel && metricasDisponibles.includes(metricaSel)
      ? metricaSel
      : (exp?.metrica ?? metricasDisponibles[0] ?? 'tiempo_completacion')

  // Escenarios presentes en `resumen`
  const escenariosEnResumen = useMemo(() => {
    const set = new Set<string>()
    for (const f of exp?.resumen ?? []) {
      if (f.escenario != null && String(f.escenario).trim() !== '') {
        set.add(String(f.escenario))
      }
    }
    return Array.from(set)
  }, [exp])

  const escenarioActivo =
    escenarioSel &&
    (escenarioSel === 'todos' || escenariosEnResumen.includes(escenarioSel))
      ? escenarioSel
      : escenariosEnResumen.length === 1
        ? escenariosEnResumen[0]
        : 'todos'

  // Parámetros del barrido que realmente varían (> 1 valor distinto)
  const parametrosBarrido = useMemo(() => {
    if (!exp) return []
    const resumen = exp.resumen ?? []
    const candidatos = Object.keys(exp.barrido ?? {})
    const variables = candidatos.filter((k) => {
      const valsDef = exp.barrido[k]
      if (Array.isArray(valsDef) && valsDef.length > 1) return true
      const distintos = new Set(
        resumen
          .map((f) => f[k])
          .filter((v) => v != null && String(v).trim() !== '')
          .map((v) => String(v)),
      )
      return distintos.size > 1
    })
    return variables
  }, [exp])

  const paramActivo =
    paramSel && parametrosBarrido.includes(paramSel)
      ? paramSel
      : (parametrosBarrido[0] ?? null)

  // Filas de resumen filtradas por escenario (si se eligió uno específico)
  const filasResumenActivas = useMemo(() => {
    const todas = exp?.resumen ?? []
    if (escenarioActivo === 'todos' || escenariosEnResumen.length <= 1) {
      return todas
    }
    return todas.filter((f) => String(f.escenario ?? '') === escenarioActivo)
  }, [exp, escenarioActivo, escenariosEnResumen.length])

  // Gráfica de barras: media ± IC95 por estrategia (o por escenario si no hay estrategias)
  const graficaBarras = useMemo<{
    datos: Record<string, string | number | null | undefined>[]
    series: SerieBarra[]
    subtitulo: string
  }>(() => {
    if (!exp || filasResumenActivas.length === 0) {
      return { datos: [], series: [], subtitulo: '' }
    }
    const colMedia = `${metricaActiva}_media`
    const colIc = `${metricaActiva}_ic95`
    const tieneEstrategias = filasResumenActivas.some(
      (f) => f.estrategia != null && String(f.estrategia).trim() !== '',
    )

    // Si hay estrategias y un solo parámetro binario/chico (≤ 3 valores) con un solo escenario,
    // agrupamos barras por ese parámetro para mostrar media ± IC95 exactos sin mezclar condiciones.
    const paramAgrupar =
      tieneEstrategias &&
      parametrosBarrido.length === 1 &&
      (escenarioActivo !== 'todos' || escenariosEnResumen.length <= 1)
        ? parametrosBarrido[0]
        : null

    const valsParamAgrupar = paramAgrupar
      ? Array.from(
          new Set(
            filasResumenActivas
              .map((f) => f[paramAgrupar])
              .filter((v) => v != null && String(v).trim() !== '')
              .map((v) => String(v)),
          ),
        )
      : []

    if (
      paramAgrupar &&
      valsParamAgrupar.length >= 2 &&
      valsParamAgrupar.length <= 3
    ) {
      const porEstrategia = new Map<
        string,
        Record<string, string | number | null | undefined>
      >()
      const series: SerieBarra[] = valsParamAgrupar.map((val, idx) => {
        const k = `s_${claveSegura(val)}`
        return {
          clave: k,
          etiqueta: `${paramAgrupar} = ${formatoValorParam(val)}`,
          color: PALETA_SERIES[idx % PALETA_SERIES.length],
          claveError: `${k}_ic`,
        }
      })

      for (const fila of filasResumenActivas) {
        const est = String(fila.estrategia ?? '—')
        const valP = String(fila[paramAgrupar] ?? '')
        const media = leerNumero(fila[colMedia])
        const ic = leerNumero(fila[colIc]) ?? 0
        if (media == null) continue
        const k = `s_${claveSegura(valP)}`
        const obj = porEstrategia.get(est) ?? {
          categoria: etiquetaEstrategia(est),
        }
        obj[k] = Number(media.toFixed(2))
        obj[`${k}_ic`] = Number(ic.toFixed(2))
        porEstrategia.set(est, obj)
      }

      return {
        datos: Array.from(porEstrategia.values()),
        series,
        subtitulo: `Barras agrupadas por ${paramAgrupar} con barras de error al 95 %.`,
      }
    }

    // Si hay múltiples escenarios y `escenarioActivo === 'todos'` con estrategias, una serie por escenario
    if (
      tieneEstrategias &&
      escenarioActivo === 'todos' &&
      escenariosEnResumen.length > 1 &&
      escenariosEnResumen.length <= 5 &&
      parametrosBarrido.length === 0
    ) {
      const porEst = new Map<
        string,
        Record<string, string | number | null | undefined>
      >()
      const series: SerieBarra[] = escenariosEnResumen.map((esc, idx) => {
        const k = `e_${claveSegura(esc)}`
        return {
          clave: k,
          etiqueta: esc,
          color: PALETA_SERIES[idx % PALETA_SERIES.length],
          claveError: `${k}_ic`,
        }
      })

      for (const fila of filasResumenActivas) {
        const est = String(fila.estrategia ?? '—')
        const esc = String(fila.escenario ?? '')
        const media = leerNumero(fila[colMedia])
        const ic = leerNumero(fila[colIc]) ?? 0
        if (media == null) continue
        const k = `e_${claveSegura(esc)}`
        const obj = porEst.get(est) ?? { categoria: etiquetaEstrategia(est) }
        obj[k] = Number(media.toFixed(2))
        obj[`${k}_ic`] = Number(ic.toFixed(2))
        porEst.set(est, obj)
      }

      return {
        datos: Array.from(porEst.values()),
        series,
        subtitulo:
          'Una serie por escenario; las barras de error muestran el intervalo de confianza al 95 %.',
      }
    }

    // Caso general: agrupar por estrategia (o por escenario si el estudio no compara estrategias)
    const mapa = new Map<string, { suma: number; ic: number; n: number }>()
    for (const fila of filasResumenActivas) {
      const clave = tieneEstrategias
        ? String(fila.estrategia ?? '—')
        : String(fila.escenario ?? '—')
      const media = leerNumero(fila[colMedia])
      if (media == null) continue
      const ic = leerNumero(fila[colIc]) ?? 0
      const prev = mapa.get(clave) ?? { suma: 0, ic: 0, n: 0 }
      mapa.set(clave, {
        suma: prev.suma + media,
        ic: prev.ic + ic,
        n: prev.n + 1,
      })
    }

    const datos = Array.from(mapa.entries()).map(([clave, acc]) => ({
      categoria: tieneEstrategias ? etiquetaEstrategia(clave) : clave,
      media: Number((acc.suma / acc.n).toFixed(2)),
      ic95: Number((acc.ic / acc.n).toFixed(2)),
    }))

    return {
      datos,
      series: [
        {
          clave: 'media',
          etiqueta: etiquetaMetrica(metricaActiva),
          color: 'var(--chart-1)',
          claveError: 'ic95',
        },
      ],
      subtitulo:
        'Las barras de error muestran el intervalo de confianza al 95 %.',
    }
  }, [
    exp,
    filasResumenActivas,
    metricaActiva,
    parametrosBarrido,
    escenarioActivo,
    escenariosEnResumen,
  ])

  // Gráfica de sensibilidad (métrica vs parámetro, una serie por estrategia/escenario)
  const sensibilidad = useMemo<{
    datos: Record<string, string | number | null>[]
    series: SerieLinea[]
  }>(() => {
    if (!exp || !paramActivo) return { datos: [], series: [] }
    const colMedia = `${metricaActiva}_media`
    const filasValidas = filasResumenActivas.filter(
      (f) =>
        f[paramActivo] != null &&
        String(f[paramActivo]).trim() !== '' &&
        leerNumero(f[colMedia]) != null,
    )
    if (filasValidas.length === 0) return { datos: [], series: [] }

    const estrategiasUnicas = new Set(
      filasValidas
        .map((f) => f.estrategia)
        .filter((v) => v != null && String(v).trim() !== '')
        .map((v) => String(v)),
    )
    const escenariosUnicos = new Set(
      filasValidas
        .map((f) => f.escenario)
        .filter((v) => v != null && String(v).trim() !== '')
        .map((v) => String(v)),
    )
    const otrosParams = parametrosBarrido.filter((p) => p !== paramActivo)

    // Determinar etiqueta de serie por fila
    const etiquetaSerieDe = (f: Record<string, unknown>): string => {
      const partes: string[] = []
      if (estrategiasUnicas.size > 0) {
        partes.push(etiquetaEstrategia(String(f.estrategia ?? '')))
      }
      if (escenariosUnicos.size > 1 || partes.length === 0) {
        partes.push(String(f.escenario ?? 'Escenario'))
      }
      if (otrosParams.length === 1) {
        const p = otrosParams[0]
        partes.push(`${p}=${formatoValorParam(f[p])}`)
      }
      return partes.join(' · ')
    }

    // Pivotear por valor del parámetro en X
    const puntosMap = new Map<
      string,
      {
        rawParam: string
        paramNum: number
        porSerie: Map<string, { suma: number; n: number }>
      }
    >()
    const ordenSeries: string[] = []

    for (const f of filasValidas) {
      const rawParam = String(f[paramActivo])
      const media = leerNumero(f[colMedia])
      if (media == null) continue
      const serieEtiq = etiquetaSerieDe(f)
      if (!ordenSeries.includes(serieEtiq)) ordenSeries.push(serieEtiq)

      let punto = puntosMap.get(rawParam)
      if (!punto) {
        punto = {
          rawParam,
          paramNum: Number(rawParam),
          porSerie: new Map(),
        }
        puntosMap.set(rawParam, punto)
      }
      const prev = punto.porSerie.get(serieEtiq) ?? { suma: 0, n: 0 }
      punto.porSerie.set(serieEtiq, {
        suma: prev.suma + media,
        n: prev.n + 1,
      })
    }

    const series: SerieLinea[] = ordenSeries.map((etiq, idx) => ({
      clave: `s${idx}`,
      etiqueta: etiq,
      color: PALETA_SERIES[idx % PALETA_SERIES.length],
    }))

    const datos = Array.from(puntosMap.values())
      .sort((a, b) =>
        Number.isFinite(a.paramNum) && Number.isFinite(b.paramNum)
          ? a.paramNum - b.paramNum
          : a.rawParam.localeCompare(b.rawParam, 'es-MX'),
      )
      .map((p) => {
        const fila: Record<string, string | number | null> = {
          param: formatoValorParam(p.rawParam),
        }
        ordenSeries.forEach((etiq, idx) => {
          const acc = p.porSerie.get(etiq)
          fila[`s${idx}`] = acc ? Number((acc.suma / acc.n).toFixed(2)) : null
        })
        return fila
      })

    return { datos, series }
  }, [exp, paramActivo, metricaActiva, filasResumenActivas, parametrosBarrido])

  // Métricas presentes en la tabla de comparación pareada
  const metricasComparacion = useMemo(() => {
    const set = new Set<string>()
    for (const f of exp?.comparacion ?? []) {
      if (f.metrica) set.add(String(f.metrica))
    }
    return Array.from(set)
  }, [exp])

  const metricaCompActiva = useMemo(() => {
    if (metricaCompSel === 'todas') return 'todas'
    if (metricaCompSel && metricasComparacion.includes(metricaCompSel)) {
      return metricaCompSel
    }
    if (exp?.metrica && metricasComparacion.includes(exp.metrica)) {
      return exp.metrica
    }
    return metricasComparacion[0] ?? 'todas'
  }, [metricaCompSel, metricasComparacion, exp])

  const filasComparacion = useMemo(() => {
    return (exp?.comparacion ?? []).filter((f) => {
      if (
        escenarioActivo !== 'todos' &&
        escenariosEnResumen.length > 1 &&
        f.escenario &&
        String(f.escenario) !== escenarioActivo
      ) {
        return false
      }
      if (
        metricaCompActiva !== 'todas' &&
        f.metrica &&
        String(f.metrica) !== metricaCompActiva
      ) {
        return false
      }
      return true
    })
  }, [exp, escenarioActivo, escenariosEnResumen.length, metricaCompActiva])

  const columnasParamComp = useMemo(() => {
    if (filasComparacion.length === 0) return []
    return parametrosBarrido.filter((p) =>
      filasComparacion.some(
        (f) => f[p] != null && String(f[p]).trim() !== '',
      ),
    )
  }, [filasComparacion, parametrosBarrido])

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

  const mostrarColEscenarioComp =
    new Set(filasComparacion.map((f) => String(f.escenario ?? ''))).size > 1
  const mostrarColMetricaComp = metricaCompActiva === 'todas'
  const tieneMediasComp = filasComparacion.some(
    (f) => leerNumero(f.media_base) != null || leerNumero(f.media_estrategia) != null,
  )
  const tieneCambioPctComp = filasComparacion.some(
    (f) => leerNumero(f.cambio_pct) != null,
  )
  const tieneParesComp = filasComparacion.some(
    (f) => leerNumero(f.pares) != null,
  )

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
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
          <p className="pl-10 text-sm text-muted-foreground">
            {exp.descripcion}
          </p>
          <div className="flex flex-wrap items-center gap-2 pt-1 pl-10 text-xs text-muted-foreground">
            <Badge variant="secondary">
              Métrica principal: {etiquetaMetrica(exp.metrica)}
            </Badge>
            {exp.referencia && (
              <Badge variant="outline">
                Referencia: {etiquetaEstrategia(exp.referencia)}
              </Badge>
            )}
            {exp.filas > 0 && (
              <span>{formatoEntero(exp.filas)} corridas totales</span>
            )}
            <span>·</span>
            <span>{formatoFecha(exp.creado)}</span>
          </div>
        </div>

        {/* Filtros globales de métrica y escenario */}
        <div className="flex flex-wrap items-center gap-2 pl-10 sm:pl-0">
          {escenariosEnResumen.length > 1 && (
            <Select value={escenarioActivo} onValueChange={setEscenarioSel}>
              <SelectTrigger
                className="w-48"
                aria-label="Filtrar por escenario"
              >
                <SelectValue placeholder="Escenario" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="todos">Todos los escenarios</SelectItem>
                {escenariosEnResumen.map((esc) => (
                  <SelectItem key={esc} value={esc}>
                    {esc}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          )}

          {metricasDisponibles.length > 1 && (
            <Select value={metricaActiva} onValueChange={setMetricaSel}>
              <SelectTrigger className="w-56" aria-label="Elegir métrica">
                <SelectValue placeholder="Métrica" />
              </SelectTrigger>
              <SelectContent>
                {metricasDisponibles.map((m) => (
                  <SelectItem key={m} value={m}>
                    {etiquetaMetrica(m)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          )}
        </div>
      </div>

      {/* Media ± IC95 */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">
            Media ± IC 95 % — {etiquetaMetrica(metricaActiva)}
          </CardTitle>
          <CardDescription>{graficaBarras.subtitulo}</CardDescription>
        </CardHeader>
        <CardContent>
          <GraficaBarras
            datos={graficaBarras.datos}
            claveCategoria="categoria"
            altura={300}
            series={graficaBarras.series}
          />
        </CardContent>
      </Card>

      {/* Sensibilidad si hay barrido con parámetro variable */}
      {paramActivo && sensibilidad.datos.length > 0 && (
        <Card>
          <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle className="text-base">
                Sensibilidad respecto a{' '}
                <code className="font-mono text-sm">{paramActivo}</code>
              </CardTitle>
              <CardDescription>
                Evolución de {etiquetaMetrica(metricaActiva)} a lo largo del
                barrido (una serie por estrategia/escenario).
              </CardDescription>
            </div>
            {parametrosBarrido.length > 1 && (
              <Select value={paramActivo} onValueChange={setParamSel}>
                <SelectTrigger
                  className="w-60"
                  aria-label="Elegir parámetro de barrido"
                >
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {parametrosBarrido.map((p) => (
                    <SelectItem key={p} value={p}>
                      {p}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            )}
          </CardHeader>
          <CardContent>
            <GraficaLineas
              datos={sensibilidad.datos}
              claveX="param"
              altura={280}
              mostrarPuntos
              series={sensibilidad.series}
            />
          </CardContent>
        </Card>
      )}

      {/* Tabla de comparación pareada */}
      {(exp.comparacion ?? []).length > 0 && (
        <Card className="overflow-hidden">
          <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle className="text-base">
                Comparación pareada contra referencia (
                {exp.referencia ? etiquetaEstrategia(exp.referencia) : 'base'})
              </CardTitle>
              <CardDescription>
                Diferencia semilla por semilla (estrategia − referencia) con
                intervalo de confianza t de Student al 95 %.
              </CardDescription>
            </div>
            {metricasComparacion.length > 1 && (
              <Select
                value={metricaCompActiva}
                onValueChange={setMetricaCompSel}
              >
                <SelectTrigger
                  className="w-60"
                  aria-label="Filtrar métrica en comparación"
                >
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="todas">
                    Todas las métricas ({metricasComparacion.length})
                  </SelectItem>
                  {metricasComparacion.map((m) => (
                    <SelectItem key={m} value={m}>
                      {etiquetaMetrica(m)}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            )}
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  {mostrarColEscenarioComp && <TableHead>Escenario</TableHead>}
                  {columnasParamComp.map((p) => (
                    <TableHead key={p} className="font-mono text-xs">
                      {p}
                    </TableHead>
                  ))}
                  <TableHead>Estrategia</TableHead>
                  {mostrarColMetricaComp && <TableHead>Métrica</TableHead>}
                  {tieneMediasComp && (
                    <>
                      <TableHead className="text-right">Media ref.</TableHead>
                      <TableHead className="text-right">Media est.</TableHead>
                    </>
                  )}
                  <TableHead className="text-right">Diferencia</TableHead>
                  <TableHead className="text-right">± IC 95 %</TableHead>
                  {tieneCambioPctComp && (
                    <TableHead className="text-right">Cambio %</TableHead>
                  )}
                  {tieneParesComp && (
                    <TableHead className="text-right">Pares</TableHead>
                  )}
                  <TableHead className="text-right">Veredicto</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {filasComparacion.map((fila, idx) => {
                  const claveM = String(fila.metrica ?? exp.metrica)
                  const diff = leerNumero(
                    fila.diferencia ?? fila.diferencia_media,
                  )
                  const ic = leerNumero(fila.ic95)
                  const mBase = leerNumero(fila.media_base)
                  const mEst = leerNumero(fila.media_estrategia)
                  const cambioPct = leerNumero(fila.cambio_pct)
                  const pares = leerNumero(fila.pares)

                  return (
                    <TableRow key={idx}>
                      {mostrarColEscenarioComp && (
                        <TableCell className="font-mono text-xs">
                          {String(fila.escenario ?? '—')}
                        </TableCell>
                      )}
                      {columnasParamComp.map((p) => (
                        <TableCell key={p} className="font-mono text-xs">
                          {formatoValorParam(fila[p])}
                        </TableCell>
                      ))}
                      <TableCell className="font-medium">
                        {etiquetaEstrategia(String(fila.estrategia ?? '—'))}
                      </TableCell>
                      {mostrarColMetricaComp && (
                        <TableCell className="text-xs text-muted-foreground">
                          {etiquetaMetrica(claveM)}
                        </TableCell>
                      )}
                      {tieneMediasComp && (
                        <>
                          <TableCell className="text-right font-mono text-xs text-muted-foreground">
                            {mBase != null
                              ? formatoValorMetrica(claveM, mBase, {
                                  compacto: true,
                                })
                              : '—'}
                          </TableCell>
                          <TableCell className="text-right font-mono text-xs">
                            {mEst != null
                              ? formatoValorMetrica(claveM, mEst, {
                                  compacto: true,
                                })
                              : '—'}
                          </TableCell>
                        </>
                      )}
                      <TableCell className="text-right font-mono text-xs font-medium">
                        {diff == null
                          ? '—'
                          : diff > 0
                            ? `+${formatoDecimal(diff, 2)}`
                            : formatoDecimal(diff, 2)}
                      </TableCell>
                      <TableCell className="text-right font-mono text-xs text-muted-foreground">
                        {ic != null ? `± ${formatoDecimal(ic, 2)}` : '—'}
                      </TableCell>
                      {tieneCambioPctComp && (
                        <TableCell className="text-right font-mono text-xs">
                          {cambioPct == null
                            ? '—'
                            : cambioPct > 0
                              ? `+${formatoPorcentaje(cambioPct, 1)}`
                              : formatoPorcentaje(cambioPct, 1)}
                        </TableCell>
                      )}
                      {tieneParesComp && (
                        <TableCell className="text-right font-mono text-xs text-muted-foreground">
                          {pares != null ? formatoEntero(pares) : '—'}
                        </TableCell>
                      )}
                      <TableCell className="text-right">
                        {badgeVeredicto(String(fila.veredicto ?? 'no concluyente'))}
                      </TableCell>
                    </TableRow>
                  )
                })}
                {filasComparacion.length === 0 && (
                  <TableRow>
                    <TableCell
                      colSpan={10}
                      className="py-6 text-center text-xs text-muted-foreground"
                    >
                      Sin filas de comparación para el filtro seleccionado.
                    </TableCell>
                  </TableRow>
                )}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      )}
    </div>
  )
}
