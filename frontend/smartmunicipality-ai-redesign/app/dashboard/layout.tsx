import { Sidebar } from '@/components/dashboard/sidebar'
import { Topbar } from '@/components/dashboard/topbar'
import { AuthConsistencyBanner } from '@/components/dashboard/auth-consistency'
import { isLocalAuthMode } from '@/lib/auth-mode'

// AUTH_MODE is read at request time (runtime configuration, e.g. Docker Compose).
export const dynamic = 'force-dynamic'

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  const localMode = isLocalAuthMode()

  return (
    <div className="flex min-h-svh bg-background">
      <Sidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar localMode={localMode} />
        <main className="mx-auto w-full max-w-[1680px] flex-1 px-4 py-7 sm:px-6 md:py-9 xl:px-9">
          <AuthConsistencyBanner frontendLocal={localMode} />
          {children}
        </main>
      </div>
    </div>
  )
}
