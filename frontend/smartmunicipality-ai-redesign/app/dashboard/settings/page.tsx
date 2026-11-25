import type { Metadata } from 'next'
import { CircleCheck, CircleHelp, ShieldCheck } from 'lucide-react'
import { PageHeader } from '@/components/dashboard/page-header'
import { ApiConnectionCard } from '@/components/dashboard/api-connection-card'
import { ProfileCard } from '@/components/dashboard/profile-card'
import { TeamsCard } from '@/components/dashboard/teams-card'
import { Card, CardHeader, CardDescription, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { isLocalAuthMode } from '@/lib/auth-mode'

export const metadata: Metadata = { title: 'Settings' }

export const dynamic = 'force-dynamic'

export default function SettingsPage() {
  const localAuth = isLocalAuthMode()
  const settings = [
    {
      icon: ShieldCheck,
      title: 'Access & security',
      description: localAuth
        ? 'AUTH_MODE=local: the dashboard is open without sign-in. Use only on a local or demo deployment.'
        : 'Sign-in is handled by Supabase Auth. Set AUTH_MODE=local only for a local/demo deployment without Supabase.',
      status: localAuth ? 'Local mode (no authentication)' : 'Supabase Auth',
    },
    {
      icon: CircleHelp,
      title: 'Data sources',
      description:
        'Every page uses your saved inspections: Road Damage, History, Review, Dashboard, Analytics and Map. The validated severity is manual; an automatic suggestion (rule r1-heuristic-1) is shown separately. Positions come only from photo GPS EXIF when you choose to save them. Waste detection is not available (no waste model is served).',
      status: 'Real data only',
    },
  ]

  return (
    <div className="mx-auto flex max-w-4xl flex-col gap-6">
      <PageHeader eyebrow="Workspace" title="Settings" description="Connection state of the inference API and deployment setup." />
      <div className="flex flex-col gap-4">
        <ProfileCard localMode={localAuth} />
        <ApiConnectionCard />
        {!localAuth && <TeamsCard />}
        {settings.map(({ icon: Icon, title, description, status }) => (
          <Card key={title}>
            <CardHeader className="flex-row items-start gap-4">
              <span className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-secondary text-brand-dark">
                <Icon aria-hidden className="size-5" />
              </span>
              <div className="flex min-w-0 flex-1 flex-col gap-1">
                <CardTitle>{title}</CardTitle>
                <CardDescription>{description}</CardDescription>
                <div className="pt-2">
                  <Badge variant="secondary">{status}</Badge>
                </div>
              </div>
            </CardHeader>
          </Card>
        ))}
      </div>
      <p className="flex items-center gap-2 text-xs text-muted-foreground">
        <CircleCheck aria-hidden className="size-4" />
        No secret value is displayed here. Configuration is read from environment variables (see .env.example).
      </p>
    </div>
  )
}
