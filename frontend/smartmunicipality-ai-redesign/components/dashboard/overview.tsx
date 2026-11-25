'use client'

import Link from 'next/link'
import { ArrowRight, Construction, Gauge, ImageIcon, ListChecks, MapPin, ScanSearch, Timer } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Empty, EmptyContent, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from '@/components/ui/empty'
import { KpiCard } from '@/components/dashboard/kpi-card'
import { ClassDistributionChart, StatusChart, TrendsChart } from '@/components/dashboard/charts'
import { InspectionsTable } from '@/components/anomalies/anomalies-table'
import { MapLegend, MapView } from '@/components/map/map-view'
import { QueryState } from '@/components/shared/query-state'
import { useInspectionList, useInspectionLocations, useInspectionStats, useInspectionTrends } from '@/hooks/use-inspections'

const SURFACE =
  'gap-0 rounded-xl border-0 bg-card py-0 ring-0 ' +
  'shadow-[0_0_0_1px_var(--border),0_1px_2px_0_rgb(0_0_0/0.04)] ' +
  'transition-[box-shadow,transform] duration-300 ease-out ' +
  'hover:shadow-[0_0_0_1px_var(--border),0_8px_24px_-8px_rgb(0_0_0/0.12)]'
const HEADER = 'border-b border-border/60 px-5 py-4 sm:px-6'
const TITLE = 'text-[15px] font-semibold leading-none tracking-tight text-foreground'
const DESCRIPTION = 'mt-1.5 text-[13px] leading-snug text-muted-foreground'
const BODY = 'px-5 py-5 sm:px-6'
const KPI_CELL =
  'h-full [&>*]:h-full [&>*]:rounded-xl [&>*]:transition-all [&>*]:duration-300 [&>*]:ease-out ' +
  'hover:[&>*]:-translate-y-0.5 hover:[&>*]:shadow-[0_8px_24px_-10px_rgb(0_0_0/0.16)]'
const TABLE =
  'overflow-x-auto rounded-lg shadow-[0_0_0_1px_var(--border)] [&_table]:w-full [&_table]:tabular-nums [&_thead]:bg-muted/50'

const fmt = (n: number) => n.toLocaleString('en-US')

/** Operations overview computed by the API on the signed-in user's inspections only. */
export function DashboardOverview() {
  const stats = useInspectionStats()
  const trends = useInspectionTrends('day', 14)
  const locations = useInspectionLocations(200)
  const recent = useInspectionList({ page: 1, page_size: 6, sort: '-created_at' })
  const s = stats.data

  if (s && s.total_inspections === 0) {
    return (
      <Card className={SURFACE}>
        <CardContent className={BODY}>
          <Empty className="border-0" data-testid="dashboard-empty">
            <EmptyHeader>
              <EmptyMedia variant="icon">
                <ScanSearch aria-hidden />
              </EmptyMedia>
              <EmptyTitle>No inspection yet</EmptyTitle>
              <EmptyDescription>
                Indicators, trends and the map are computed from your saved inspections. Analyse a road image to start.
              </EmptyDescription>
            </EmptyHeader>
            <EmptyContent>
              <Button render={<Link href="/dashboard/road-damage" />} nativeButton={false}>
                Analyze a road image
              </Button>
            </EmptyContent>
          </Empty>
        </CardContent>
      </Card>
    )
  }

  return (
    <QueryState
      ready={stats.ready}
      userId={stats.userId}
      error={stats.error}
      isLoading={stats.isLoading || !s}
      onRetry={() => void stats.mutate()}
      label="indicators"
      rows={4}
    >
      {s && (
        <div className="flex flex-col gap-6 lg:gap-8">
          <section aria-label="Key indicators" className="grid grid-cols-2 gap-3 md:grid-cols-4 lg:gap-4" data-testid="kpis">
            <div className={KPI_CELL}>
              <KpiCard label="Inspections" value={fmt(s.total_inspections)} hint={`${fmt(s.distinct_images)} distinct images`} icon={ImageIcon} />
            </div>
            <div className={KPI_CELL}>
              <KpiCard
                label="Segmented regions"
                value={fmt(s.regions_total)}
                hint={`${fmt(s.regions_by_class.crack ?? 0)} crack · ${fmt(s.regions_by_class.pothole ?? 0)} pothole`}
                icon={Construction}
              />
            </div>
            <div className={KPI_CELL}>
              <KpiCard
                label="Awaiting review"
                value={fmt(s.status_counts.new)}
                hint={`${fmt(s.status_counts.confirmed)} confirmed · ${fmt(s.status_counts.resolved)} resolved`}
                icon={ListChecks}
              />
            </div>
            <div className={KPI_CELL}>
              <KpiCard
                label="Median inference"
                value={s.inference_ms ? `${Math.round(s.inference_ms.median)} ms` : '–'}
                hint={s.inference_ms ? `p95 ${Math.round(s.inference_ms.p95)} ms · server-side, per image` : undefined}
                icon={Timer}
              />
            </div>
            <div className={KPI_CELL}>
              <KpiCard
                label="High / critical (manual)"
                value={fmt((s.severity_counts.high ?? 0) + (s.severity_counts.critical ?? 0))}
                hint={
                  s.suggested_severity_counts
                    ? `${fmt(s.severity_counts.unset)} not assessed · ${fmt((s.suggested_severity_counts.high ?? 0) + (s.suggested_severity_counts.critical ?? 0))} suggested high/critical`
                    : `${fmt(s.severity_counts.unset)} not assessed yet`
                }
                icon={Gauge}
                tone="critical"
              />
            </div>
            <div className={KPI_CELL}>
              <KpiCard
                label="With pothole"
                value={fmt(s.inspections_by_class.pothole ?? 0)}
                hint={`${fmt(s.inspections_by_class.crack ?? 0)} with crack`}
                icon={Construction}
              />
            </div>
            <div className={`${KPI_CELL} col-span-2`}>
              <KpiCard
                label="Geolocated"
                value={s.location_storage ? fmt(s.located_inspections ?? 0) : '–'}
                hint={s.location_storage ? 'Real GPS from photo EXIF, saved on request' : 'GPS storage not enabled (database migration 3 pending)'}
                icon={MapPin}
              />
            </div>
          </section>

          <div className="grid gap-4 lg:gap-6 xl:grid-cols-3">
            <Card className={`${SURFACE} xl:col-span-2`}>
              <CardHeader className={HEADER}>
                <CardTitle className={TITLE}>Inspection trend</CardTitle>
                <CardDescription className={DESCRIPTION}>Inspections and segmented regions per day, last 14 days (UTC)</CardDescription>
              </CardHeader>
              <CardContent className={BODY}>
                <QueryState ready={trends.ready} userId={trends.userId} error={trends.error} isLoading={trends.isLoading || !trends.data} onRetry={() => void trends.mutate()} label="trends">
                  {trends.data && <TrendsChart points={trends.data.points} bucket="day" />}
                </QueryState>
              </CardContent>
            </Card>
            <Card className={SURFACE}>
              <CardHeader className={HEADER}>
                <CardTitle className={TITLE}>Regions by class</CardTitle>
                <CardDescription className={DESCRIPTION}>All your inspections</CardDescription>
              </CardHeader>
              <CardContent className={`${BODY} flex flex-1 flex-col justify-center`}>
                <ClassDistributionChart regionsByClass={s.regions_by_class} />
              </CardContent>
            </Card>
          </div>

          <div className="grid gap-4 lg:gap-6 xl:grid-cols-3">
            <Card className={`${SURFACE} overflow-hidden xl:col-span-2`}>
              <CardHeader className={HEADER}>
                <CardTitle className={TITLE}>Map preview</CardTitle>
                <CardDescription className={DESCRIPTION}>Only inspections with a real GPS position</CardDescription>
                <CardAction>
                  <Button variant="outline" size="sm" render={<Link href="/dashboard/map" />} nativeButton={false}>
                    Open map
                    <ArrowRight data-icon="inline-end" aria-hidden />
                  </Button>
                </CardAction>
              </CardHeader>
              <CardContent className={`${BODY} flex flex-col gap-4`}>
                <QueryState ready={locations.ready} userId={locations.userId} error={locations.error} isLoading={locations.isLoading || !locations.data} onRetry={() => void locations.mutate()} label="locations">
                  {locations.data && locations.data.points.length > 0 ? (
                    <>
                      <div className="relative h-72 overflow-hidden rounded-lg bg-muted/40 shadow-[0_0_0_1px_var(--border)]">
                        <MapView points={locations.data.points} interactive={false} />
                      </div>
                      <MapLegend />
                    </>
                  ) : (
                    <p className="rounded-lg bg-muted/40 px-4 py-6 text-sm text-muted-foreground" data-testid="map-preview-empty">
                      {locations.data?.location_storage === false
                        ? 'GPS positions cannot be stored yet: the database needs migration 3.'
                        : 'No inspection has a GPS position. Positions come only from photo EXIF data, when you choose to save them.'}
                    </p>
                  )}
                </QueryState>
              </CardContent>
            </Card>
            <Card className={SURFACE}>
              <CardHeader className={HEADER}>
                <CardTitle className={TITLE}>Review status</CardTitle>
                <CardDescription className={DESCRIPTION}>Manual workflow</CardDescription>
              </CardHeader>
              <CardContent className={BODY}>
                <StatusChart statusCounts={s.status_counts} />
              </CardContent>
            </Card>
          </div>

          <Card className={SURFACE}>
            <CardHeader className={HEADER}>
              <CardTitle className={TITLE}>Recent inspections</CardTitle>
              <CardDescription className={DESCRIPTION}>Your latest saved analyses</CardDescription>
              <CardAction>
                <Button variant="ghost" size="sm" render={<Link href="/dashboard/anomalies" />} nativeButton={false}>
                  Review all
                  <ArrowRight data-icon="inline-end" aria-hidden />
                </Button>
              </CardAction>
            </CardHeader>
            <CardContent className="p-3 sm:p-4">
              <QueryState ready={recent.ready} userId={recent.userId} error={recent.error} isLoading={recent.isLoading || !recent.data} onRetry={() => void recent.mutate()} label="recent inspections">
                {recent.data && (
                  <div className={TABLE}>
                    <InspectionsTable rows={recent.data.items} compact />
                  </div>
                )}
              </QueryState>
            </CardContent>
          </Card>
        </div>
      )}
    </QueryState>
  )
}
