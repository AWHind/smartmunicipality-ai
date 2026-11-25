import type { LucideIcon } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { cn } from '@/lib/utils'

export function KpiCard({
  label,
  value,
  hint,
  icon: Icon,
  tone = 'default',
}: {
  label: string
  value: string
  hint?: string
  icon: LucideIcon
  tone?: 'default' | 'critical'
}) {
  return (
    <Card className={cn('transition-shadow duration-200 hover:shadow-md hover:shadow-foreground/[0.04]', tone === 'critical' && 'ring-destructive/30')}>
      <CardHeader className="flex flex-row items-center justify-between gap-3">
        <CardTitle className="text-xs font-medium text-muted-foreground sm:text-sm">{label}</CardTitle>
        <span
          className={cn(
            'flex size-9 shrink-0 items-center justify-center rounded-xl',
            tone === 'critical' ? 'bg-destructive/10 text-destructive' : 'bg-secondary text-primary',
          )}
        >
          <Icon className="size-4" aria-hidden />
        </span>
      </CardHeader>
      <CardContent className="flex flex-col gap-1.5">
        <p className="font-mono text-[1.7rem] font-semibold tracking-[-0.04em] tabular-nums text-foreground sm:text-3xl">{value}</p>
        {hint && <p className="text-xs leading-5 text-muted-foreground">{hint}</p>}
      </CardContent>
    </Card>
  )
}
