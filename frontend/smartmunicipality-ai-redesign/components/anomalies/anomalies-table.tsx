'use client'

import { MapPin } from 'lucide-react'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { SeverityBadge, StatusBadge, SuggestedSeverityBadge } from '@/components/shared/badges'
import type { InspectionSummary } from '@/lib/api/types'
import { cn } from '@/lib/utils'

export function formatDate(iso: string) {
  return new Date(iso).toLocaleString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    timeZone: 'UTC',
  })
}

/**
 * Persisted inspections (GET /inspections). Severity shows the validated (manual) value; when none
 * is set, the automatic suggestion is shown with a distinct dashed "Suggested" badge.
 */
export function InspectionsTable({
  rows,
  compact = false,
  onSelect,
  selectedId,
}: {
  rows: InspectionSummary[]
  compact?: boolean
  onSelect?: (row: InspectionSummary) => void
  selectedId?: number
}) {
  const showTeam = !compact && rows.some((r) => r.assigned_team)
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>#</TableHead>
          <TableHead>File</TableHead>
          <TableHead className="text-right">Regions</TableHead>
          {!compact && <TableHead className="hidden text-right sm:table-cell">Crack · Pothole</TableHead>}
          <TableHead>Status</TableHead>
          <TableHead>Severity</TableHead>
          {showTeam && <TableHead className="hidden xl:table-cell">Team</TableHead>}
          {!compact && <TableHead className="hidden md:table-cell">GPS</TableHead>}
          <TableHead className="hidden lg:table-cell">Created (UTC)</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.map((r) => (
          <TableRow
            key={r.id}
            data-testid="inspection-row"
            data-state={r.id === selectedId ? 'selected' : undefined}
            className={cn(onSelect && 'cursor-pointer')}
            onClick={onSelect ? () => onSelect(r) : undefined}
          >
            <TableCell className="font-mono text-xs">
              {onSelect ? (
                <button
                  type="button"
                  className="underline-offset-4 hover:underline focus-visible:underline focus-visible:outline-none"
                  onClick={(e) => {
                    e.stopPropagation()
                    onSelect(r)
                  }}
                >
                  #{r.id}
                </button>
              ) : (
                `#${r.id}`
              )}
            </TableCell>
            <TableCell className="max-w-48 truncate" title={r.original_filename ?? undefined}>
              {r.original_filename ?? '–'}
            </TableCell>
            <TableCell className="text-right font-mono text-xs tabular-nums">{r.region_count}</TableCell>
            {!compact && (
              <TableCell className="hidden text-right font-mono text-xs tabular-nums sm:table-cell">
                {r.regions_by_class.crack ?? 0} · {r.regions_by_class.pothole ?? 0}
              </TableCell>
            )}
            <TableCell>
              <StatusBadge status={r.status} />
            </TableCell>
            <TableCell>
              {r.severity ? (
                <SeverityBadge severity={r.severity} />
              ) : r.suggested_severity ? (
                <SuggestedSeverityBadge severity={r.suggested_severity} />
              ) : (
                <span className="text-muted-foreground">–</span>
              )}
            </TableCell>
            {showTeam && (
              <TableCell className="hidden max-w-32 truncate text-xs xl:table-cell" title={r.assigned_team ?? undefined}>
                {r.assigned_team ?? <span className="text-muted-foreground">–</span>}
              </TableCell>
            )}
            {!compact && (
              <TableCell className="hidden md:table-cell">
                {r.has_location ? (
                  <MapPin className="size-4 text-primary" aria-label="GPS position stored" />
                ) : (
                  <span className="text-muted-foreground">–</span>
                )}
              </TableCell>
            )}
            <TableCell className="hidden font-mono text-xs text-muted-foreground lg:table-cell">{formatDate(r.created_at)}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}
