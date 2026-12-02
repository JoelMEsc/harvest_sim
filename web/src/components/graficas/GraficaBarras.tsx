import {
  Bar,
  BarChart,
  CartesianGrid,
  ErrorBar,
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

export interface SerieBarra {
  clave: string
  etiqueta: string
  color: string
  claveError?: string
}

interface PropsGraficaBarras {
  datos: Record<string, string | number | null | undefined>[]
  claveCategoria: string
  series: SerieBarra[]
  altura?: number
  formatoY?: (v: number) => string
}

export function GraficaBarras({
  datos,
  claveCategoria,
  series,
  altura = 280,
  formatoY,
}: PropsGraficaBarras) {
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
      <BarChart data={datos} margin={{ top: 10, right: 12, left: 4, bottom: 4 }}>
        <CartesianGrid
          strokeDasharray="3 3"
          vertical={false}
          stroke="var(--border)"
          strokeOpacity={0.85}
        />
        <XAxis
          dataKey={claveCategoria}
          tickLine={false}
          axisLine={false}
          tickMargin={8}
        />
        <YAxis
          tickLine={false}
          axisLine={false}
          tickMargin={6}
          width={64}
          tickFormatter={formatoY}
        />
        <ChartTooltip content={<ChartTooltipContent />} />
        {series.length > 1 && <ChartLegend content={<ChartLegendContent />} />}
        {series.map((s) => (
          <Bar
            key={s.clave}
            dataKey={s.clave}
            fill={`var(--color-${s.clave})`}
            radius={[6, 6, 0, 0]}
            maxBarSize={48}
            isAnimationActive={false}
          >
            {s.claveError && (
              <ErrorBar
                dataKey={s.claveError}
                width={6}
                strokeWidth={1.75}
                stroke="var(--foreground)"
              />
            )}
          </Bar>
        ))}
      </BarChart>
    </ChartContainer>
  )
}
