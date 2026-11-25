import type { Metadata } from 'next'
import { PageHeader } from '@/components/dashboard/page-header'
import { AnalysisHistory } from './report-export'

export const metadata: Metadata = { title: 'History & Reports' }

export default function HistoryPage() {
  return (
    <div className="mx-auto flex max-w-7xl flex-col gap-6">
      <PageHeader
        eyebrow="Operations · Archive"
        title="History & reports"
        description="Road inspections saved on the server for your account, with their regions, status and latency. Export them as CSV."
      />
      <AnalysisHistory />
    </div>
  )
}
