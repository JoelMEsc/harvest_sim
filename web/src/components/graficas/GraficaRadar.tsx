import {
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
} from 'recharts'
import {
  ChartContainer,
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from '@/components/ui/chart'

export interface SerieRadar {
  clave: string
  etiqueta: string
  color: string
}

interface PropsGraficaRadar {
  datos: Record<string, string | number>[]
  claveEje: string
  series: SerieRadar[]
  altura?: number
}

export function GraficaRadar({
  datos,
  claveEje,
  series,
  altura = 320,
}: PropsGraficaRadar) {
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
        Selecciona al menos dos corridas para visualizar el radar.
      </div>
    )
  }

  return (
    <ChartContainer
      config={config}
      className="mx-auto w-full max-w-[540px]"
      style={{ height: altura }}
    >
      <RadarChart data={datos}>
        <PolarGrid stroke="var(--border)" />
        <PolarAngleAxis
          dataKey={claveEje}
          tick={{ fontSize: 11, fill: 'var(--muted-foreground)' }}
        />
        <PolarRadiusAxis
          domain={[0, 100]}
          tick={{ fontSize: 10, fill: 'var(--muted-foreground)' }}
        />
        <ChartTooltip content={<ChartTooltipContent />} />
        <ChartLegend content={<ChartLegendContent />} />
        {series.map((s) => (
          <Radar
            key={s.clave}
            name={s.etiqueta}
            dataKey={s.clave}
            stroke={`var(--color-${s.clave})`}
            fill={`var(--color-${s.clave})`}
            fillOpacity={0.18}
            strokeWidth={2}
            isAnimationActive={false}
          />
        ))}
      </RadarChart>
    </ChartContainer>
  )
}
