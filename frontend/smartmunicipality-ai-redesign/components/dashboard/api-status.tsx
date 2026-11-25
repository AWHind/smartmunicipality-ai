'use client'

import Link from 'next/link'
import { useApiStatus } from '@/hooks/use-api-status'
import { cn } from '@/lib/utils'

const COPY = {
  not_configured: { label: 'Backend not connected', dot: 'bg-muted-foreground' },
  checking: { label: 'Checking backend…', dot: 'bg-warning animate-pulse' },
  online: { label: 'Inference API online', dot: 'bg-brand' },
  degraded: { label: 'API up · model not loaded', dot: 'bg-warning' },
  offline: { label: 'Inference API offline', dot: 'bg-destructive' },
}

export function ApiStatusPill({ className }: { className?: string }) {
  const { state } = useApiStatus()
  const c = COPY[state]
  return (
    <Link
      href="/dashboard/settings"
      className={cn(
        'inline-flex items-center gap-2 rounded-full border border-border bg-card px-3 py-1 font-mono text-xs text-muted-foreground transition-colors hover:text-foreground',
        className,
      )}
    >
      <span aria-hidden className={cn('size-2 rounded-full', c.dot)} />
      <span>{c.label}</span>
    </Link>
  )
}
