import {
  CartesianGrid,
  Line,
  LineChart,
  XAxis,
  YAxis,
} from 'recharts'
import {
  ChartContainer,
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from '@/components/ui/chart'

export interface SerieLinea {
  clave: string
  etiqueta: string
  color: string
  punteada?: boolean
}

interface PropsGraficaLineas {
  datos: object[]
  claveX: string
  series: SerieLinea[]
  altura?: number
  etiquetaX?: string
  mostrarPuntos?: boolean
  formatoX?: (v: string | number) => string
  formatoY?: (v: number) => string
}

export function GraficaLineas({
  datos,
  claveX,
  series,
  altura = 260,
  mostrarPuntos = false,
  formatoX,
  formatoY,
}: PropsGraficaLineas) {
  const config: ChartConfig = {}
  for (const s of series) {
    config[s.clave] = {
      label: s.etiqueta,
      color: s.color,
    }
  }

  if (datos.length === 0) {
    return (
      <div
        className="flex items-center justify-center rounded-lg border border-dashed text-sm text-muted-foreground"
        style={{ height: altura }}
      >
        Sin datos disponibles para graficar.
      </div>
    )
  }

  return (
    <ChartContainer
      config={config}
      className="w-full"
      style={{ height: altura }}
    >
      <LineChart data={datos} margin={{ top: 8, right: 12, left: 4, bottom: 4 }}>
        <CartesianGrid
          strokeDasharray="3 3"
          vertical={false}
          stroke="var(--border)"
          strokeOpacity={0.85}
        />
        <XAxis
          dataKey={claveX}
          tickLine={false}
          axisLine={false}
          tickMargin={8}
          minTickGap={28}
          tickFormatter={formatoX}
        />
        <YAxis
          tickLine={false}
          axisLine={false}
          tickMargin={6}
          width={56}
          tickFormatter={formatoY}
        />
        <ChartTooltip content={<ChartTooltipContent />} />
        {series.length > 1 && <ChartLegend content={<ChartLegendContent />} />}
        {series.map((s) => (
          <Line
            key={s.clave}
            type="monotone"
            dataKey={s.clave}
            stroke={`var(--color-${s.clave})`}
            strokeWidth={2}
            strokeDasharray={s.punteada ? '5 4' : undefined}
            dot={mostrarPuntos ? { r: 3.5, strokeWidth: 1.5 } : false}
            activeDot={{ r: 5 }}
            connectNulls
            isAnimationActive={false}
          />
        ))}
      </LineChart>
    </ChartContainer>
  )
}
