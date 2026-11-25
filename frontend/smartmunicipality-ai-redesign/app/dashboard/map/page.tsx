import type { Metadata } from 'next'
import { PageHeader } from '@/components/dashboard/page-header'
import { CityMap } from '@/components/map/city-map'

export const metadata: Metadata = { title: 'City Map' }

export default function CityMapPage() {
  return (
    <div className="mx-auto flex max-w-7xl flex-col gap-5">
      <PageHeader
        eyebrow="Operations · City map"
        title="Inspection map"
        description="Your inspections that have a real GPS position (from photo EXIF data). No location is ever estimated."
      />
      <CityMap />
    </div>
  )
}
