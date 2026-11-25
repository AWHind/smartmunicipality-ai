import type { Metadata } from 'next'
import Link from 'next/link'
import { Button } from '@/components/ui/button'
import { PageHeader } from '@/components/dashboard/page-header'
import { DashboardOverview } from '@/components/dashboard/overview'

export const metadata: Metadata = { title: 'Dashboard' }

const ENTER = 'motion-safe:animate-in motion-safe:fade-in-0 motion-safe:slide-in-from-bottom-1 motion-safe:duration-500'

export default function DashboardPage() {
  return (
    <div
      className={
        'relative isolate mx-auto flex w-full max-w-[88rem] flex-col gap-6 pb-10 lg:gap-8 ' +
        'before:pointer-events-none before:absolute before:inset-x-0 before:-top-24 before:-z-10 before:h-80 ' +
        'before:bg-[radial-gradient(60%_100%_at_50%_0%,color-mix(in_oklab,var(--primary)_9%,transparent),transparent)] ' +
        ENTER
      }
    >
      <div className="border-b border-border/60 pb-6 [&_h1]:tracking-tight">
        <PageHeader
          eyebrow="Operations overview"
          title="Road condition at a glance"
          description="Indicators computed from your saved road inspections: segmented regions, manual review status and severity, latency and real GPS positions."
          actions={
            <Button render={<Link href="/dashboard/road-damage" />} nativeButton={false}>
              New analysis
            </Button>
          }
        />
      </div>
      <DashboardOverview />
    </div>
  )
}
