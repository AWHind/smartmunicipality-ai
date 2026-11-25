import { Badge } from '@/components/ui/badge'
import type { InspectionStatus, Severity } from '@/lib/api/types'
import { cn } from '@/lib/utils'

/** Severity is always a MANUAL assessment (the model outputs none). */
const SEVERITY_STYLE: Record<Severity, { dot: string; label: string }> = {
  low: { dot: 'bg-chart-5', label: 'Low' },
  medium: { dot: 'bg-warning', label: 'Medium' },
  high: { dot: 'bg-destructive/70', label: 'High' },
  critical: { dot: 'bg-destructive', label: 'Critical' },
}

export function SeverityBadge({ severity }: { severity: Severity }) {
  const s = SEVERITY_STYLE[severity]
  return (
    <Badge
      variant="outline"
      className={cn('gap-1.5 bg-card', severity === 'critical' && 'border-destructive/40 text-destructive')}
    >
      <span aria-hidden className={cn('size-1.5 rounded-full', s.dot)} />
      {s.label}
    </Badge>
  )
}

/**
 * AUTOMATIC suggestion (rule r1-heuristic-1 on the model outputs). Dashed outline and the
 * "Suggested" prefix keep it visually distinct from the validated (manual) severity.
 */
export function SuggestedSeverityBadge({ severity }: { severity: Severity }) {
  const s = SEVERITY_STYLE[severity]
  return (
    <Badge variant="outline" className="gap-1.5 border-dashed bg-transparent text-muted-foreground" title="Automatic suggestion, not validated">
      <span aria-hidden className={cn('size-1.5 rounded-full opacity-70', s.dot)} />
      Suggested: {s.label}
    </Badge>
  )
}

/** Manual review workflow of a persisted inspection (backend statuses). */
const STATUS_STYLE: Record<InspectionStatus, { label: string; className: string }> = {
  new: { label: 'New', className: 'bg-secondary text-secondary-foreground border-brand/30' },
  in_review: { label: 'In review', className: 'bg-warning/10 text-warning-foreground border-warning/30' },
  confirmed: { label: 'Confirmed', className: 'bg-destructive/10 text-destructive border-destructive/30' },
  false_positive: { label: 'False positive', className: 'bg-muted text-muted-foreground border-border' },
  assigned: { label: 'Assigned', className: 'bg-muted text-foreground border-border' },
  resolved: { label: 'Resolved', className: 'bg-forest text-forest-foreground border-forest' },
}

export function StatusBadge({ status }: { status: InspectionStatus }) {
  const s = STATUS_STYLE[status]
  return (
    <Badge variant="outline" className={s.className}>
      {s.label}
    </Badge>
  )
}

/** Signature element: detection-frame corner brackets. */
export function DetectionFrame({ className, color = 'currentColor' }: { className?: string; color?: string }) {
  const corner = 'absolute size-3 border-[1.5px]'
  return (
    <span aria-hidden className={cn('pointer-events-none absolute inset-0', className)} style={{ color }}>
      <span className={cn(corner, 'left-0 top-0 rounded-tl-sm border-r-0 border-b-0')} style={{ borderColor: color }} />
      <span className={cn(corner, 'right-0 top-0 rounded-tr-sm border-l-0 border-b-0')} style={{ borderColor: color }} />
      <span className={cn(corner, 'bottom-0 left-0 rounded-bl-sm border-r-0 border-t-0')} style={{ borderColor: color }} />
      <span className={cn(corner, 'bottom-0 right-0 rounded-br-sm border-l-0 border-t-0')} style={{ borderColor: color }} />
    </span>
  )
}
