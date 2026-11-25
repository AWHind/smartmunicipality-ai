'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { Logo } from '@/components/brand/logo'
import { cn } from '@/lib/utils'
import { NAV_GROUPS } from './nav-config'

export function SidebarNav({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname()
  return (
    <nav aria-label="Dashboard" className="flex flex-col gap-7">
      {NAV_GROUPS.map((group) => (
        <div key={group.label} className="flex flex-col gap-1.5">
          <p className="px-3 pb-1 font-mono text-[9px] font-semibold uppercase tracking-[0.18em] text-sidebar-foreground/45">
            {group.label}
          </p>
          <ul className="flex flex-col gap-1">
            {group.items.map(({ href, label, icon: Icon }) => {
              const active = href === '/dashboard' ? pathname === href : pathname.startsWith(href)
              return (
                <li key={href}>
                  <Link
                    href={href}
                    onClick={onNavigate}
                    aria-current={active ? 'page' : undefined}
                    className={cn(
                      'relative flex items-center gap-3 rounded-xl px-3 py-2.5 text-[13px] transition-colors',
                      active
                        ? 'bg-sidebar-accent font-semibold text-sidebar-accent-foreground shadow-sm shadow-black/10'
                        : 'text-sidebar-foreground/72 hover:bg-sidebar-accent/55 hover:text-sidebar-foreground',
                    )}
                  >
                    {active && <span aria-hidden className="absolute inset-y-2 left-0 w-[3px] rounded-full bg-sidebar-primary" />}
                    <Icon className={cn('size-4 shrink-0', active && 'text-sidebar-primary')} aria-hidden />
                    {label}
                  </Link>
                </li>
              )
            })}
          </ul>
        </div>
      ))}
    </nav>
  )
}

export function Sidebar() {
  return (
    <aside className="sticky top-0 hidden h-svh w-[17rem] shrink-0 flex-col gap-8 border-r border-sidebar-border bg-sidebar px-4 py-6 text-sidebar-foreground lg:flex">
      <div className="px-2">
        <Logo href="/dashboard" inverse />
        <p className="mt-3 pl-0.5 font-mono text-[9px] uppercase tracking-[0.16em] text-sidebar-foreground/45">City operations platform</p>
      </div>
      <SidebarNav />
      <div className="mt-auto rounded-2xl border border-sidebar-border bg-sidebar-accent/45 p-4">
        <div className="mb-2.5 flex items-center gap-2">
          <span className="size-1.5 rounded-full bg-sidebar-primary" aria-hidden />
          <p className="font-mono text-[9px] font-semibold uppercase tracking-[0.15em] text-sidebar-foreground/65">Your workspace</p>
        </div>
        <p className="text-xs leading-relaxed text-sidebar-foreground/70">
          Every figure, chart and map point comes from your own saved road inspections. Waste detection is not available yet.
        </p>
      </div>
    </aside>
  )
}
