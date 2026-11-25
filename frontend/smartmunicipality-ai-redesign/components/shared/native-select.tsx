'use client'

import { cn } from '@/lib/utils'

export interface SelectOption {
  value: string
  label: string
}

/** Labelled native <select> styled like the design-system inputs (accessible, testable). */
export function NativeSelect({
  label,
  value,
  onChange,
  options,
  className,
  hideLabel = true,
}: {
  label: string
  value: string
  onChange: (value: string) => void
  options: SelectOption[]
  className?: string
  hideLabel?: boolean
}) {
  return (
    <label className={cn('flex flex-col gap-1 text-xs text-muted-foreground', className)}>
      <span className={cn(hideLabel && 'sr-only')}>{label}</span>
      <select
        aria-label={label}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="h-8 rounded-lg border border-input bg-background px-2.5 text-sm text-foreground outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50"
      >
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </label>
  )
}

export const STATUS_OPTIONS: SelectOption[] = [
  { value: 'new', label: 'New' },
  { value: 'in_review', label: 'In review' },
  { value: 'confirmed', label: 'Confirmed' },
  { value: 'false_positive', label: 'False positive' },
  { value: 'assigned', label: 'Assigned' },
  { value: 'resolved', label: 'Resolved' },
]

export const SEVERITY_OPTIONS: SelectOption[] = [
  { value: 'low', label: 'Low' },
  { value: 'medium', label: 'Medium' },
  { value: 'high', label: 'High' },
  { value: 'critical', label: 'Critical' },
]

export const CLASS_OPTIONS: SelectOption[] = [
  { value: 'crack', label: 'With crack' },
  { value: 'pothole', label: 'With pothole' },
]

export const ALL = 'all'
