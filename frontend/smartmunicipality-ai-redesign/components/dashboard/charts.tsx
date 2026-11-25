'use client'

import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, XAxis, YAxis } from 'recharts'
import {
  ChartContainer,
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from '@/components/ui/chart'
import type { InspectionSeverity, InspectionStatus, TrendBucket, TrendPoint } from '@/lib/api/types'
import { ROAD_CLASSES } from '@/lib/detection-classes'

/* All charts below render ONLY values computed by the API on the user's own inspections. */

const CRACK = ROAD_CLASSES.find((c) => c.id === 'crack')?.color ?? 'var(--chart-4)'
const POTHOLE = ROAD_CLASSES.find((c) => c.id === 'pothole')?.color ?? 'var(--chart-1)'

function periodLabel(iso: string, bucket: TrendBucket) {
  const d = new Date(iso)
  if (bucket === 'month') return d.toLocaleDateString('en-US', { month: 'short', year: '2-digit', timeZone: 'UTC' })
  const day = d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' })
  return bucket === 'week' ? `Wk ${day}` : day
}

const trendConfig = {
  inspections: { label: 'Inspections', color: 'var(--chart-2)' },
  crack: { label: 'Crack regions', color: CRACK },
  pothole: { label: 'Pothole regions', color: POTHOLE },
} satisfies ChartConfig

export function TrendsChart({ points, bucket }: { points: TrendPoint[]; bucket: TrendBucket }) {
  const data = points.map((p) => ({
    label: periodLabel(p.start, bucket),
    inspections: p.inspections,
    crack: p.regions_by_class.crack ?? 0,
    pothole: p.regions_by_class.pothole ?? 0,
  }))
  return (
    <ChartContainer config={trendConfig} className="aspect-auto h-64 w-full" data-testid="trends-chart">
      <AreaChart data={data} margin={{ left: -16, right: 8, top: 8 }}>
        <CartesianGrid vertical={false} />
        <XAxis dataKey="label" tickLine={false} axisLine={false} tickMargin={8} minTickGap={24} />
        <YAxis tickLine={false} axisLine={false} width={40} allowDecimals={false} />
        <ChartTooltip content={<ChartTooltipContent indicator="dot" />} />
        <Area dataKey="inspections" type="monotone" stroke="var(--color-inspections)" strokeWidth={2} fill="var(--color-inspections)" fillOpacity={0.12} />
        <Area dataKey="crack" type="monotone" stroke="var(--color-crack)" strokeWidth={2} fill="transparent" />
        <Area dataKey="pothole" type="monotone" stroke="var(--color-pothole)" strokeWidth={2} fill="transparent" />
        <ChartLegend content={<ChartLegendContent />} />
      </AreaChart>
    </ChartContainer>
  )
}

const classConfig = {
  count: { label: 'Regions' },
  crack: { label: 'Crack', color: CRACK },
  pothole: { label: 'Pothole', color: POTHOLE },
} satisfies ChartConfig

export function ClassDistributionChart({ regionsByClass }: { regionsByClass: Record<string, number> }) {
  const data = [
    { cls: 'crack', count: regionsByClass.crack ?? 0, fill: 'var(--color-crack)' },
    { cls: 'pothole', count: regionsByClass.pothole ?? 0, fill: 'var(--color-pothole)' },
  ]
  return (
    <ChartContainer config={classConfig} className="aspect-auto h-48 w-full" data-testid="class-chart">
      <BarChart data={data} layout="vertical" margin={{ left: 8, right: 16 }}>
        <XAxis type="number" hide allowDecimals={false} />
        <YAxis dataKey="cls" type="category" tickLine={false} axisLine={false} width={70} tickFormatter={(v) => classConfig[v as 'crack' | 'pothole']?.label ?? v} />
        <ChartTooltip cursor={false} content={<ChartTooltipContent hideLabel />} />
        <Bar dataKey="count" radius={6}>
          {data.map((d) => (
            <Cell key={d.cls} fill={d.fill} />
          ))}
        </Bar>
      </BarChart>
    </ChartContainer>
  )
}

export const STATUS_LABEL: Record<InspectionStatus, string> = {
  new: 'New',
  in_review: 'In review',
  confirmed: 'Confirmed',
  false_positive: 'False positive',
  assigned: 'Assigned',
  resolved: 'Resolved',
}

const statusConfig = { count: { label: 'Inspections', color: 'var(--chart-2)' } } satisfies ChartConfig

export function StatusChart({ statusCounts }: { statusCounts: Record<InspectionStatus, number> }) {
  const data = (Object.keys(STATUS_LABEL) as InspectionStatus[]).map((s) => ({ status: STATUS_LABEL[s], count: statusCounts[s] ?? 0 }))
  return (
    <ChartContainer config={statusConfig} className="aspect-auto h-56 w-full" data-testid="status-chart">
      <BarChart data={data} layout="vertical" margin={{ left: 8, right: 16 }}>
        <XAxis type="number" hide allowDecimals={false} />
        <YAxis dataKey="status" type="category" tickLine={false} axisLine={false} width={96} />
        <ChartTooltip cursor={false} content={<ChartTooltipContent hideLabel />} />
        <Bar dataKey="count" fill="var(--color-count)" radius={6} />
      </BarChart>
    </ChartContainer>
  )
}

const SEVERITY_ORDER: (InspectionSeverity | 'unset')[] = ['critical', 'high', 'medium', 'low', 'unset']
const SEVERITY_FILL: Record<InspectionSeverity | 'unset', string> = {
  critical: 'var(--severity-critical)',
  high: 'var(--severity-high)',
  medium: 'var(--severity-medium)',
  low: 'var(--severity-low)',
  unset: 'var(--muted-foreground)',
}
const severityConfig = { count: { label: 'Inspections' } } satisfies ChartConfig

/**
 * Counts per severity level. Manual counts use 'unset' (not assessed); automatic suggestions
 * use 'none' (nothing segmented): pass `emptyKey` / `emptyLabel` accordingly.
 */
export function SeverityChart({
  severityCounts,
  emptyKey = 'unset',
  emptyLabel = 'Not assessed',
  testId = 'severity-chart',
}: {
  severityCounts: Partial<Record<string, number>>
  emptyKey?: 'unset' | 'none'
  emptyLabel?: string
  testId?: string
}) {
  const data = SEVERITY_ORDER.map((s) => ({
    severity: s === 'unset' ? emptyLabel : s[0].toUpperCase() + s.slice(1),
    key: s,
    count: severityCounts[s === 'unset' ? emptyKey : s] ?? 0,
  }))
  return (
    <ChartContainer config={severityConfig} className="aspect-auto h-56 w-full" data-testid={testId}>
      <BarChart data={data} margin={{ left: -16, right: 8, top: 8 }}>
        <CartesianGrid vertical={false} />
        <XAxis dataKey="severity" tickLine={false} axisLine={false} tickMargin={8} />
        <YAxis tickLine={false} axisLine={false} width={40} allowDecimals={false} />
        <ChartTooltip cursor={false} content={<ChartTooltipContent hideLabel />} />
        <Bar dataKey="count" radius={6}>
          {data.map((d) => (
            <Cell key={d.key} fill={SEVERITY_FILL[d.key]} />
          ))}
        </Bar>
      </BarChart>
    </ChartContainer>
  )
}
