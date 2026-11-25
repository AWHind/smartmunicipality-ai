import type { Metadata } from 'next'
import { PageHeader } from '@/components/dashboard/page-header'
import { DetectionWorkspace } from '@/components/detection/detection-workspace'
import { ROAD_SAMPLES } from '@/lib/samples'

export const metadata: Metadata = { title: 'Road Damage Detection' }

export default function RoadDamagePage() {
  return (
    <div className="mx-auto flex max-w-7xl flex-col">
      <PageHeader
        eyebrow="Detection · Road"
        title="Road damage analysis"
        description="Semantic segmentation of cracks and potholes with the served R1 model (U-Net / ResNet-34, ONNX). Each region comes with its box, contour, confidence and pixel statistics."
      />
      <DetectionWorkspace samples={ROAD_SAMPLES} />
    </div>
  )
}
