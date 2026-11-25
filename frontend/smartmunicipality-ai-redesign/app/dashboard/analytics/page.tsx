import type { Metadata } from 'next'
import { PageHeader } from '@/components/dashboard/page-header'
import { AnalyticsView } from '@/components/dashboard/analytics-view'

export const metadata: Metadata = { title: 'Analytics' }

export default function AnalyticsPage() {
  return (
    <div className="mx-auto flex max-w-7xl flex-col gap-6">
      <PageHeader
        eyebrow="Operations · Insights"
        title="Inspection analytics"
        description="Trends and distributions computed from your saved road inspections."
      />
      <AnalyticsView />
    </div>
  )
}
