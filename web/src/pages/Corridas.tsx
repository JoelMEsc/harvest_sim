import { useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import { ArrowUpDown, GitCompareArrows, Search, X } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { Checkbox } from '@/components/ui/checkbox'
import { Skeleton } from '@/components/ui/skeleton'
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
import { Card, CardContent } from '@/components/ui/card'
import { EstadoVacio } from '@/components/comun/EstadoVacio'
import { listarCorridas } from '@/lib/firestore'
import {
  etiquetaEstrategia,
  etiquetaGrupo,
  formatoEntero,
  formatoFecha,
  formatoHoras,
  formatoMXN,
  formatoPorcentaje,
  horasRealesCorrida,
} from '@/lib/formato'
import type { Corrida } from '@/types/datos'

type ColumnaOrden =
  | 'creado'
  | 'escenario'
  | 'estrategia'
  | 'tiempo'
  | 'ocio'
  | 'ganancia'

export function Corridas() {
  const navigate = useNavigate()
  const { data: corridas, isLoading } = useQuery({
    queryKey: ['corridas'],
    queryFn: listarCorridas,
  })

  const [busqueda, setBusqueda] = useState('')
  const [escenarioFiltro, setEscenarioFiltro] = useState('todos')
  const [grupoFiltro, setGrupoFiltro] = useState('todos')
  const [estrategiaFiltro, setEstrategiaFiltro] = useState('todas')
  const [ordenPor, setOrdenPor] = useState<ColumnaOrden>('creado')
  const [ordenAsc, setOrdenAsc] = useState(false)
  const [seleccionadas, setSeleccionadas] = useState<string[]>([])

  const opciones = useMemo(() => {
    const lista = corridas ?? []
    return {
      escenarios: Array.from(new Set(lista.map((c) => c.escenario))).sort(),
      grupos: Array.from(new Set(lista.map((c) => c.grupo))).sort(),
      estrategias: Array.from(new Set(lista.map((c) => c.estrategia))).sort(),
    }
  }, [corridas])

  const filtradas = useMemo(() => {
    const q = busqueda.trim().toLowerCase()
    const base = (corridas ?? []).filter((c) => {
      if (escenarioFiltro !== 'todos' && c.escenario !== escenarioFiltro) return false
      if (grupoFiltro !== 'todos' && c.grupo !== grupoFiltro) return false
      if (estrategiaFiltro !== 'todas' && c.estrategia !== estrategiaFiltro) return false
      if (q) {
        const texto = `${c.id} ${c.titulo} ${c.escenario} ${c.estrategia}`.toLowerCase()
        if (!texto.includes(q)) return false
      }
      return true
    })

    const valorOrden = (c: Corrida): number | string => {
      switch (ordenPor) {
        case 'escenario':
          return c.escenario
        case 'estrategia':
          return c.estrategia
        case 'tiempo':
          return c.metricas.tiempo_completacion ?? Infinity
        case 'ocio':
          return c.metricas.porcentaje_ocioso ?? Infinity
        case 'ganancia':
          return c.economia?.ganancia_cosecha ?? -Infinity
        case 'creado':
        default:
          return new Date(c.creado).getTime() || 0
      }
    }

    return [...base].sort((a, b) => {
      const va = valorOrden(a)
      const vb = valorOrden(b)
      const cmp =
        typeof va === 'number' && typeof vb === 'number'
          ? va - vb
          : String(va).localeCompare(String(vb), 'es-MX')
      return ordenAsc ? cmp : -cmp
    })
  }, [
    corridas,
    busqueda,
    escenarioFiltro,
    grupoFiltro,
    estrategiaFiltro,
    ordenPor,
    ordenAsc,
  ])

  const alternarOrden = (col: ColumnaOrden) => {
    if (ordenPor === col) {
      setOrdenAsc((prev) => !prev)
    } else {
      setOrdenPor(col)
      setOrdenAsc(col === 'tiempo' || col === 'ocio')
    }
  }

  const alternarSeleccion = (id: string) => {
    setSeleccionadas((prev) => {
      if (prev.includes(id)) return prev.filter((x) => x !== id)
      if (prev.length >= 6) {
        toast.info('Puedes comparar hasta 6 corridas a la vez.')
        return prev
      }
      return [...prev, id]
    })
  }

  const irAComparar = () => {
    if (seleccionadas.length < 2) {
      toast.info('Selecciona al menos 2 corridas para comparar.')
      return
    }
    const params = new URLSearchParams({ ids: seleccionadas.join(',') })
    void navigate(`/comparar?${params.toString()}`)
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h2 className="text-2xl font-bold tracking-tight">Corridas</h2>
          <p className="text-sm text-muted-foreground">
            Explora simulaciones publicadas, filtra por escenario o estrategia y
            selecciona de 2 a 6 para compararlas lado a lado.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {seleccionadas.length > 0 && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setSeleccionadas([])}
            >
              <X className="mr-1 size-3.5" />
              Limpiar ({seleccionadas.length})
            </Button>
          )}
          <Button
            size="sm"
            disabled={seleccionadas.length < 2}
            onClick={irAComparar}
            className="gap-1.5"
          >
            <GitCompareArrows className="size-4" />
            Comparar ({seleccionadas.length})
          </Button>
        </div>
      </div>

      {/* Barra de filtros */}
      <Card>
        <CardContent className="grid gap-3 pt-5 sm:grid-cols-2 lg:grid-cols-4">
          <div className="relative">
            <Search className="pointer-events-none absolute top-2.5 left-2.5 size-4 text-muted-foreground" />
            <Input
              value={busqueda}
              onChange={(e) => setBusqueda(e.target.value)}
              placeholder="Buscar por ID o título…"
              className="pl-8"
              aria-label="Buscar corridas"
            />
          </div>

          <Select value={escenarioFiltro} onValueChange={setEscenarioFiltro}>
            <SelectTrigger aria-label="Filtrar por escenario">
              <SelectValue placeholder="Escenario" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="todos">Todos los escenarios</SelectItem>
              {opciones.escenarios.map((e) => (
                <SelectItem key={e} value={e}>
                  {e}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>

          <Select value={grupoFiltro} onValueChange={setGrupoFiltro}>
            <SelectTrigger aria-label="Filtrar por grupo">
              <SelectValue placeholder="Grupo" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="todos">Todos los grupos</SelectItem>
              {opciones.grupos.map((g) => (
                <SelectItem key={g} value={g}>
                  {etiquetaGrupo(g)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>

          <Select value={estrategiaFiltro} onValueChange={setEstrategiaFiltro}>
            <SelectTrigger aria-label="Filtrar por estrategia">
              <SelectValue placeholder="Estrategia" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="todas">Todas las estrategias</SelectItem>
              {opciones.estrategias.map((e) => (
                <SelectItem key={e} value={e}>
                  {etiquetaEstrategia(e)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </CardContent>
      </Card>

      {isLoading ? (
        <div className="space-y-2">
          {Array.from({ length: 6 }).map((_, i) => (
            <Skeleton key={i} className="h-12 w-full rounded-lg" />
          ))}
        </div>
      ) : (corridas ?? []).length === 0 ? (
        <EstadoVacio
          titulo="Aún no hay corridas publicadas"
          descripcion="Cuando publiques resultados desde el simulador en Python aparecerán en esta tabla para filtrar y comparar."
          comando="python tools/publicar_firestore.py --todo"
        />
      ) : filtradas.length === 0 ? (
        <EstadoVacio
          titulo="Sin coincidencias con los filtros actuales"
          descripcion="Prueba limpiar la búsqueda o ampliar los criterios de escenario, grupo o estrategia."
          accion={
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setBusqueda('')
                setEscenarioFiltro('todos')
                setGrupoFiltro('todos')
                setEstrategiaFiltro('todas')
              }}
            >
              Restablecer filtros
            </Button>
          }
        />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead className="w-10" />
                  <TableHead>
                    <Button
                      variant="ghost"
                      size="sm"
                      className="-ml-3 h-8 text-xs"
                      onClick={() => alternarOrden('escenario')}
                    >
                      Corrida / Escenario
                      <ArrowUpDown className="ml-1 size-3.5" />
                    </Button>
                  </TableHead>
                  <TableHead>Grupo</TableHead>
                  <TableHead>
                    <Button
                      variant="ghost"
                      size="sm"
                      className="-ml-3 h-8 text-xs"
                      onClick={() => alternarOrden('estrategia')}
                    >
                      Estrategia
                      <ArrowUpDown className="ml-1 size-3.5" />
                    </Button>
                  </TableHead>
                  <TableHead className="text-right">Flota</TableHead>
                  <TableHead className="text-right">
                    <Button
                      variant="ghost"
                      size="sm"
                      className="-mr-3 h-8 text-xs"
                      onClick={() => alternarOrden('tiempo')}
                    >
                      Tiempo
                      <ArrowUpDown className="ml-1 size-3.5" />
                    </Button>
                  </TableHead>
                  <TableHead className="text-right">
                    <Button
                      variant="ghost"
                      size="sm"
                      className="-mr-3 h-8 text-xs"
                      onClick={() => alternarOrden('ocio')}
                    >
                      % Ocioso
                      <ArrowUpDown className="ml-1 size-3.5" />
                    </Button>
                  </TableHead>
                  <TableHead className="text-right">
                    <Button
                      variant="ghost"
                      size="sm"
                      className="-mr-3 h-8 text-xs"
                      onClick={() => alternarOrden('ganancia')}
                    >
                      Ganancia
                      <ArrowUpDown className="ml-1 size-3.5" />
                    </Button>
                  </TableHead>
                  <TableHead className="text-right">
                    <Button
                      variant="ghost"
                      size="sm"
                      className="-mr-3 h-8 text-xs"
                      onClick={() => alternarOrden('creado')}
                    >
                      Fecha
                      <ArrowUpDown className="ml-1 size-3.5" />
                    </Button>
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {filtradas.map((c) => {
                  const marcada = seleccionadas.includes(c.id)
                  return (
                    <TableRow
                      key={c.id}
                      data-state={marcada ? 'selected' : undefined}
                    >
                      <TableCell>
                        <Checkbox
                          checked={marcada}
                          onCheckedChange={() => alternarSeleccion(c.id)}
                          aria-label={`Seleccionar corrida ${c.id}`}
                        />
                      </TableCell>
                      <TableCell>
                        <Link
                          to={`/corridas/${encodeURIComponent(c.id)}`}
                          className="font-medium text-foreground hover:text-primary hover:underline"
                        >
                          {c.titulo || c.escenario}
                        </Link>
                        <div className="font-mono text-[11px] text-muted-foreground">
                          {c.id} · semilla {c.seed}
                        </div>
                      </TableCell>
                      <TableCell>
                        <Badge variant="outline" className="text-[11px]">
                          {etiquetaGrupo(c.grupo)}
                        </Badge>
                      </TableCell>
                      <TableCell>
                        <Badge variant="secondary" className="text-[11px]">
                          {etiquetaEstrategia(c.estrategia)}
                        </Badge>
                      </TableCell>
                      <TableCell className="text-right font-mono text-xs">
                        {c.mundo.num_cosechadoras}C + {c.mundo.num_carros}T
                      </TableCell>
                      <TableCell className="text-right font-mono text-xs">
                        <div>{formatoEntero(c.metricas.tiempo_completacion)} ticks</div>
                        {(() => {
                          const h = horasRealesCorrida(c)
                          return h != null ? (
                            <div className="text-[11px] text-muted-foreground">
                              {formatoHoras(h)}
                            </div>
                          ) : null
                        })()}
                      </TableCell>
                      <TableCell className="text-right font-mono text-xs">
                        {formatoPorcentaje(c.metricas.porcentaje_ocioso)}
                      </TableCell>
                      <TableCell className="text-right font-mono text-xs">
                        {c.economia ? formatoMXN(c.economia.ganancia_cosecha) : '—'}
                      </TableCell>
                      <TableCell className="text-right text-xs text-muted-foreground">
                        {formatoFecha(c.creado)}
                      </TableCell>
                    </TableRow>
                  )
                })}
              </TableBody>
            </Table>
          </div>
        </Card>
      )}
    </div>
  )
}
