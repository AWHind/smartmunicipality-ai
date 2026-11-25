'use client'

import { useState } from 'react'
import { usePathname } from 'next/navigation'
import { Menu } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Sheet, SheetContent, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { Logo } from '@/components/brand/logo'
import { ApiStatusPill } from './api-status'
import { SidebarNav } from './sidebar'
import { ALL_NAV_ITEMS } from './nav-config'
import { LogoutButton } from '@/components/auth/logout-button'

export function Topbar({ localMode = false }: { localMode?: boolean }) {
  const [open, setOpen] = useState(false)
  const pathname = usePathname()
  const current =
    ALL_NAV_ITEMS.filter((item) => (item.href === '/dashboard' ? pathname === item.href : pathname.startsWith(item.href))).pop()
      ?.label ?? 'Dashboard'

  return (
    <header className="sticky top-0 z-30 flex h-16 items-center gap-3 border-b border-border/80 bg-background/95 px-4 backdrop-blur-xl md:px-7">
      <Button variant="ghost" size="icon" className="rounded-xl lg:hidden" onClick={() => setOpen(true)}>
        <Menu aria-hidden />
        <span className="sr-only">Open navigation</span>
      </Button>
      <Sheet open={open} onOpenChange={setOpen}>
        <SheetContent side="left" className="w-72 bg-sidebar text-sidebar-foreground">
          <SheetHeader>
            <SheetTitle className="sr-only">Navigation</SheetTitle>
            <Logo href="/dashboard" inverse />
          </SheetHeader>
          <div className="px-2">
            <SidebarNav onNavigate={() => setOpen(false)} />
          </div>
        </SheetContent>
      </Sheet>
      <div className="min-w-0">
        <p className="hidden font-mono text-[9px] font-semibold uppercase tracking-[0.16em] text-muted-foreground sm:block">Municipal operations</p>
        <p className="truncate text-sm font-semibold tracking-tight text-foreground">{current}</p>
      </div>
      {localMode && (
        <span
          role="status"
          aria-label="Local mode: authentication is disabled"
          title="AUTH_MODE=local — the dashboard is open without sign-in (local or demo deployment)"
          className="inline-flex items-center gap-1.5 rounded-full border border-warning/35 bg-warning/10 px-2.5 py-1 font-mono text-[9px] font-semibold tracking-[0.12em] text-warning-foreground"
        >
          <span className="size-1.5 rounded-full bg-warning" aria-hidden />
          LOCAL MODE · NO AUTH
        </span>
      )}
      <div className="ml-auto flex items-center gap-2">
        <ApiStatusPill className="hidden sm:inline-flex" />
        {!localMode && <LogoutButton />}
      </div>
    </header>
  )
}
