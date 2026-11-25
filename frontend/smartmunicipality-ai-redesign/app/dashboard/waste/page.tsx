import type { Metadata } from 'next'
import Link from 'next/link'
import { ArrowRight, Ban } from 'lucide-react'
import { PageHeader } from '@/components/dashboard/page-header'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { WASTE_SAMPLES } from '@/lib/samples'
import { FallbackImg } from '@/components/shared/fallback-image'

export const metadata: Metadata = { title: 'Urban Waste Detection' }

/**
 * The API serves road segmentation only: `task=waste` is answered with HTTP 400
 * TASK_NOT_SUPPORTED. This page therefore never calls the inference endpoint and shows no result.
 */
export default function WastePage() {
  return (
    <div className="mx-auto flex max-w-7xl flex-col gap-6">
      <PageHeader
        eyebrow="Detection · Waste"
        title="Urban waste analysis"
        description="Detection of litter and debris in public space."
      />
      <Alert data-testid="waste-unsupported">
        <Ban aria-hidden />
        <AlertTitle>Waste segmentation is not available</AlertTitle>
        <AlertDescription>
          The current inference API serves road segmentation only (cracks and potholes). Requests with{' '}
          <code className="font-mono">task=waste</code> are rejected by the API (HTTP 400, TASK_NOT_SUPPORTED), so no
          analysis can be run here and no result is displayed.
        </AlertDescription>
      </Alert>
      <Card>
        <CardHeader>
          <CardTitle>What you can do</CardTitle>
          <CardDescription>Road damage analysis is fully operational with the served model.</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-5">
          <Button render={<Link href="/dashboard/road-damage" />} nativeButton={false} className="w-fit">
            Open road damage analysis
            <ArrowRight data-icon="inline-end" aria-hidden />
          </Button>
          <div className="grid grid-cols-2 gap-3 opacity-70 sm:grid-cols-4" aria-label="Illustrations (no analysis)">
            {WASTE_SAMPLES.map((s) => (
              <figure key={s.id} className="flex flex-col gap-1">
                <FallbackImg src={s.src} alt="" className="aspect-[4/3] w-full rounded-lg object-cover grayscale" />
                <figcaption className="truncate font-mono text-[10px] text-muted-foreground">{s.title}</figcaption>
              </figure>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
