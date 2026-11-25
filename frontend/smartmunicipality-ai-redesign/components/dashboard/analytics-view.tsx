'use client'

import { useState } from 'react'
import Link from 'next/link'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Empty, EmptyContent, EmptyDescription, EmptyHeader, EmptyTitle } from '@/components/ui/empty'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { ClassDistributionChart, SeverityChart, StatusChart, TrendsChart } from '@/components/dashboard/charts'
import { QueryState } from '@/components/shared/query-state'
import { useInspectionStats, useInspectionTrends } from '@/hooks/use-inspections'
import type { TrendBucket } from '@/lib/api/types'

const PERIODS: Record<TrendBucket, { periods: number; label: string }> = {
  day: { periods: 30, label: 'last 30 days' },
  week: { periods: 12, label: 'last 12 weeks' },
  month: { periods: 12, label: 'last 12 months' },
}

function periodText(iso: string, bucket: TrendBucket) {
  const d = new Date(iso)
  if (bucket === 'month') return d.toLocaleDateString('en-GB', { month: 'long', year: 'numeric', timeZone: 'UTC' })
  const day = d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' })
  return bucket === 'week' ? `Week of ${day}` : day
}

/** Analytics computed by the API from the user's own saved inspections (no synthetic history). */
export function AnalyticsView() {
  const [bucket, setBucket] = useState<TrendBucket>('day')
  const stats = useInspectionStats()
  const trends = useInspectionTrends(bucket, PERIODS[bucket].periods)
  const s = stats.data
  const nonEmpty = trends.data?.points.filter((p) => p.inspections > 0) ?? []

  return (
    <QueryState
      ready={stats.ready}
      userId={stats.userId}
      error={stats.error}
      isLoading={stats.isLoading || !s}
      onRetry={() => void stats.mutate()}
      label="analytics"
      rows={5}
    >
      {s && s.total_inspections === 0 ? (
        <Empty className="rounded-xl border border-border bg-card py-16" data-testid="analytics-empty">
          <EmptyHeader>
            <EmptyTitle>No data to analyse yet</EmptyTitle>
            <EmptyDescription>Charts are built only from your saved inspections. Nothing is shown until you have some.</EmptyDescription>
          </EmptyHeader>
          <EmptyContent>
            <Button render={<Link href="/dashboard/road-damage" />} nativeButton={false}>
              Analyze a road image
            </Button>
          </EmptyContent>
        </Empty>
      ) : (
        s && (
          <div className="flex flex-col gap-6">
            <Card>
              <CardHeader className="flex-row flex-wrap items-start justify-between gap-3">
                <div className="flex flex-col gap-1">
                  <CardTitle>Inspection trend</CardTitle>
                  <CardDescription>Inspections and segmented regions per period, {PERIODS[bucket].label} (UTC). Empty periods are real zeros.</CardDescription>
                </div>
                <Tabs value={bucket} onValueChange={(v) => setBucket(v as TrendBucket)}>
                  <TabsList aria-label="Period">
                    <TabsTrigger value="day">Daily</TabsTrigger>
                    <TabsTrigger value="week">Weekly</TabsTrigger>
                    <TabsTrigger value="month">Monthly</TabsTrigger>
                  </TabsList>
                </Tabs>
              </CardHeader>
              <CardContent className="flex flex-col gap-4">
                <QueryState ready={trends.ready} userId={trends.userId} error={trends.error} isLoading={trends.isLoading || !trends.data} onRetry={() => void trends.mutate()} label="trends">
                  {trends.data && (
                    <>
                      <TrendsChart points={trends.data.points} bucket={bucket} />
                      <details className="text-sm">
                        <summary className="cursor-pointer text-muted-foreground">
                          Data table ({nonEmpty.length} period{nonEmpty.length === 1 ? '' : 's'} with inspections)
                        </summary>
                        <table className="mt-2 w-full text-xs" aria-label="Trend data">
                          <thead className="text-muted-foreground">
                            <tr>
                              <th className="py-1 text-left font-normal">Period</th>
                              <th className="py-1 text-right font-normal">Inspections</th>
                              <th className="py-1 text-right font-normal">Crack</th>
                              <th className="py-1 text-right font-normal">Pothole</th>
                            </tr>
                          </thead>
                          <tbody className="font-mono tabular-nums">
                            {nonEmpty.map((p) => (
                              <tr key={p.start} data-testid="trend-row">
                                <td className="py-0.5 font-sans">{periodText(p.start, bucket)}</td>
                                <td className="py-0.5 text-right">{p.inspections}</td>
                                <td className="py-0.5 text-right">{p.regions_by_class.crack ?? 0}</td>
                                <td className="py-0.5 text-right">{p.regions_by_class.pothole ?? 0}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </details>
                    </>
                  )}
                </QueryState>
              </CardContent>
            </Card>

            <div className="grid gap-6 md:grid-cols-2">
              <Card>
                <CardHeader>
                  <CardTitle>Regions by class</CardTitle>
                  <CardDescription>
                    {s.regions_total} regions in {s.inspections_with_regions} of {s.total_inspections} inspections
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <ClassDistributionChart regionsByClass={s.regions_by_class} />
                </CardContent>
              </Card>
              <Card>
                <CardHeader>
                  <CardTitle>Review status</CardTitle>
                  <CardDescription>Manual workflow on saved inspections</CardDescription>
                </CardHeader>
                <CardContent>
                  <StatusChart statusCounts={s.status_counts} />
                </CardContent>
              </Card>
              <Card>
                <CardHeader>
                  <CardTitle>Severity (manual)</CardTitle>
                  <CardDescription>Set by reviewers; the model does not estimate severity</CardDescription>
                </CardHeader>
                <CardContent>
                  <SeverityChart severityCounts={s.severity_counts} />
                </CardContent>
              </Card>
              {s.suggested_severity_counts && (
                <Card>
                  <CardHeader>
                    <CardTitle>Severity (automatic suggestion)</CardTitle>
                    <CardDescription>
                      Rule r1-heuristic-1 on the saved model outputs: a triage aid, not a validated assessment
                    </CardDescription>
                  </CardHeader>
                  <CardContent>
                    <SeverityChart
                      severityCounts={s.suggested_severity_counts}
                      emptyKey="none"
                      emptyLabel="Nothing segmented"
                      testId="suggested-severity-chart"
                    />
                  </CardContent>
                </Card>
              )}
            </div>

            <Card>
              <CardHeader>
                <CardTitle>Inference latency</CardTitle>
                <CardDescription>Server-side model time per saved inspection (ONNX Runtime CPU)</CardDescription>
              </CardHeader>
              <CardContent>
                {s.inference_ms ? (
                  <dl className="grid grid-cols-2 gap-4 sm:grid-cols-5" data-testid="latency">
                    {(
                      [
                        ['Median', s.inference_ms.median],
                        ['Mean', s.inference_ms.mean],
                        ['p95', s.inference_ms.p95],
                        ['Min', s.inference_ms.min],
                        ['Max', s.inference_ms.max],
                      ] as const
                    ).map(([k, v]) => (
                      <div key={k} className="flex flex-col gap-0.5">
                        <dt className="text-xs text-muted-foreground">{k}</dt>
                        <dd className="font-mono text-lg tabular-nums">{Math.round(v)} ms</dd>
                      </div>
                    ))}
                  </dl>
                ) : (
                  <p className="text-sm text-muted-foreground">No measurement yet.</p>
                )}
                {s.inference_ms && <p className="mt-3 text-xs text-muted-foreground">Over {s.inference_ms.count} inspections.</p>}
              </CardContent>
            </Card>
          </div>
        )
      )}
    </QueryState>
  )
}
