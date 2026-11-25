'use client'

import dynamic from 'next/dynamic'
import { Skeleton } from '@/components/ui/skeleton'
import type { InspectionStatus } from '@/lib/api/types'

export const MapView = dynamic(() => import('./map-view-inner'), {
  ssr: false,
  loading: () => <Skeleton className="size-full rounded-none" />,
})

const LEGEND: { status: InspectionStatus; label: string; color: string }[] = [
  { status: 'new', label: 'New', color: '#0EA5E9' },
  { status: 'in_review', label: 'In review', color: '#F59E0B' },
  { status: 'confirmed', label: 'Confirmed', color: '#EF4444' },
  { status: 'assigned', label: 'Assigned', color: '#8B5CF6' },
  { status: 'resolved', label: 'Resolved', color: '#10B981' },
  { status: 'false_positive', label: 'False positive', color: '#94A3B8' },
]

export function MapLegend() {
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-xs text-muted-foreground">
      {LEGEND.map((i) => (
        <span key={i.status} className="flex items-center gap-1.5">
          <span aria-hidden className="size-2.5 rounded-full" style={{ backgroundColor: i.color }} />
          {i.label}
        </span>
      ))}
      <span>· colour = review status</span>
    </div>
  )
}
