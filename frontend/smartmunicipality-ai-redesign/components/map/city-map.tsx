'use client'

import { useState } from 'react'
import Link from 'next/link'
import { MapPinOff } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from '@/components/ui/empty'
import { SeverityBadge, StatusBadge } from '@/components/shared/badges'
import { QueryState } from '@/components/shared/query-state'
import { MapLegend, MapView } from '@/components/map/map-view'
import { useInspectionLocations } from '@/hooks/use-inspections'
import type { LocationPoint } from '@/lib/api/types'

/** Map of the user's inspections that have a REAL GPS position (photo EXIF). Nothing is estimated. */
export function CityMap() {
  const locations = useInspectionLocations(1000)
  const [selected, setSelected] = useState<LocationPoint | null>(null)
  const data = locations.data

  return (
    <QueryState
      ready={locations.ready}
      userId={locations.userId}
      error={locations.error}
      isLoading={locations.isLoading || !data}
      onRetry={() => void locations.mutate()}
      label="map data"
      rows={6}
    >
      {data && (
        <div className="flex flex-col gap-4">
          <p className="text-sm text-muted-foreground" data-testid="map-coverage">
            {data.located_inspections} of {data.total_inspections} inspection{data.total_inspections === 1 ? '' : 's'} have a GPS
            position. Positions are read from the photo&apos;s EXIF data only when you choose to save them; inspections
            without one are not placed on the map.
          </p>
          {!data.location_storage ? (
            <Empty className="rounded-xl border border-border bg-card py-14" data-testid="map-storage-disabled">
              <EmptyHeader>
                <EmptyMedia variant="icon">
                  <MapPinOff aria-hidden />
                </EmptyMedia>
                <EmptyTitle>GPS positions are not enabled yet</EmptyTitle>
                <EmptyDescription>
                  The inspection database has not been migrated to store positions (migration 3). {data.reason}
                </EmptyDescription>
              </EmptyHeader>
            </Empty>
          ) : data.points.length === 0 ? (
            <Empty className="rounded-xl border border-border bg-card py-14" data-testid="map-empty">
              <EmptyHeader>
                <EmptyMedia variant="icon">
                  <MapPinOff aria-hidden />
                </EmptyMedia>
                <EmptyTitle>No geolocation data available</EmptyTitle>
                <EmptyDescription>
                  None of your inspections has a GPS position. On the Road Damage page, tick “Save photo GPS location” before
                  analysing a photo that contains GPS EXIF data.
                </EmptyDescription>
              </EmptyHeader>
              <Button render={<Link href="/dashboard/road-damage" />} nativeButton={false} variant="outline">
                Go to Road Damage
              </Button>
            </Empty>
          ) : (
            <div className="grid gap-4 xl:grid-cols-[1fr_320px]">
              <section aria-label="Inspection map" className="flex flex-col gap-3">
                <div className="h-[min(68vh,720px)] min-h-[380px] overflow-hidden rounded-xl border border-border bg-card">
                  <MapView points={data.points} onSelect={setSelected} selectedId={selected?.inspection_id} />
                </div>
                <MapLegend />
              </section>
              <Card>
                <CardHeader>
                  <CardTitle>{selected ? `Inspection #${selected.inspection_id}` : 'Select a point'}</CardTitle>
                  <CardDescription>
                    {selected ? selected.original_filename ?? 'Unnamed file' : `${data.points.length} geolocated inspection(s) shown`}
                  </CardDescription>
                </CardHeader>
                <CardContent className="flex flex-col gap-3 text-sm" data-testid="map-selection">
                  {selected ? (
                    <>
                      <div className="flex flex-wrap gap-2">
                        <StatusBadge status={selected.status} />
                        {selected.severity && <SeverityBadge severity={selected.severity} />}
                      </div>
                      <dl className="grid grid-cols-2 gap-x-3 gap-y-1 text-xs">
                        <dt className="text-muted-foreground">Regions</dt>
                        <dd className="font-mono">
                          {selected.region_count} ({selected.regions_by_class.crack ?? 0} crack · {selected.regions_by_class.pothole ?? 0} pothole)
                        </dd>
                        <dt className="text-muted-foreground">Position</dt>
                        <dd className="font-mono">
                          {selected.latitude.toFixed(5)}, {selected.longitude.toFixed(5)}
                        </dd>
                        <dt className="text-muted-foreground">Source</dt>
                        <dd>Photo EXIF</dd>
                        <dt className="text-muted-foreground">Created</dt>
                        <dd>{new Date(selected.created_at).toLocaleString('en-GB', { timeZone: 'UTC' })} UTC</dd>
                      </dl>
                      <Button render={<Link href={`/dashboard/anomalies?inspection=${selected.inspection_id}`} />} nativeButton={false} size="sm">
                        Open in review
                      </Button>
                    </>
                  ) : (
                    <p className="text-muted-foreground">Click a marker to see its inspection.</p>
                  )}
                </CardContent>
              </Card>
            </div>
          )}
        </div>
      )}
    </QueryState>
  )
}
