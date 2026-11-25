import Link from 'next/link'
import { cn } from '@/lib/utils'

export function LogoMark({ className, inverse = false }: { className?: string; inverse?: boolean }) {
  return (
    <span
      aria-hidden
      className={cn(
        'relative flex size-8 shrink-0 items-center justify-center rounded-lg bg-forest text-brand',
        inverse && 'bg-white/10 text-brand',
        className,
      )}
    >
      <svg viewBox="0 0 24 24" fill="none" className="size-5">
        <path d="M4 20V7.5L12 4l8 3.5V20" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M2.75 20.5h18.5M8 20v-6.5h3V20M14 20v-9h3v9" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
        <circle cx="12" cy="8.5" r="1" fill="currentColor" />
      </svg>
    </span>
  )
}

export function Logo({
  href = '/',
  className,
  compact = false,
  inverse = false,
}: {
  href?: string
  className?: string
  compact?: boolean
  inverse?: boolean
}) {
  return (
    <Link
      href={href}
      className={cn('flex items-center gap-2.5 font-semibold tracking-tight', inverse && 'text-sidebar-foreground', className)}
    >
      <LogoMark inverse={inverse} />
      {!compact && (
        <span className="flex items-baseline gap-1 text-[15px]">
          SmartMunicipality
          <span className={cn('font-mono text-xs font-medium', inverse ? 'text-brand' : 'text-brand-dark')}>AI</span>
        </span>
      )}
      {compact && <span className="sr-only">SmartMunicipality AI</span>}
    </Link>
  )
}
