import { Suspense } from 'react'
import type { Metadata } from 'next'
import { PageHeader } from '@/components/dashboard/page-header'
import { AnomaliesManager } from '@/components/anomalies/anomalies-manager'

export const metadata: Metadata = { title: 'Review & interventions' }

export default function AnomaliesPage() {
  return (
    <>
      <PageHeader
        eyebrow="Operations"
        title="Review & interventions"
        description="Review your saved inspections: confirm or reject model regions, set a manual severity, track interventions with statuses and notes."
      />
      <Suspense>
        <AnomaliesManager />
      </Suspense>
    </>
  )
}
