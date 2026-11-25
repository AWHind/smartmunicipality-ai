'use client'

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Separator } from '@/components/ui/separator'
import { SuggestedSeverityBadge } from '@/components/shared/badges'
import type { AnalysisResult } from '@/lib/api/types'
import { labelForClass, type DetectionClass } from '@/lib/detection-classes'

function ms(v: number) {
  return `${v.toFixed(v < 10 ? 1 : 0)} ms`
}

function pct(v: number, digits = 2) {
  return `${(v * 100).toFixed(digits)}%`
}

/** Everything the API actually returned for one analysis, without extrapolation. */
export function ResultsPanel({ result, classes }: { result: AnalysisResult; classes: DetectionClass[] }) {
  const byClass = classes.map((c) => ({
    ...c,
    regions: result.detections.filter((d) => d.label === c.id).length,
  }))
  const t = result.timing

  return (
    <Card data-testid="results-panel">
      <CardHeader>
        <CardTitle>Analysis result</CardTitle>
        <CardDescription>
          Regions are areas segmented by the model, not confirmed defects: field inspection is required.
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4 text-sm">
        <dl className="grid grid-cols-3 gap-3">
          <div className="flex flex-col gap-0.5">
            <dt className="text-xs text-muted-foreground">Regions</dt>
            <dd className="font-mono text-xl tabular-nums" data-testid="region-count">
              {result.detections.length}
            </dd>
          </div>
          {byClass.map((c) => (
            <div key={c.id} className="flex flex-col gap-0.5">
              <dt className="flex items-center gap-1.5 text-xs text-muted-foreground">
                <span aria-hidden className="size-2 rounded-sm" style={{ backgroundColor: c.color }} />
                {c.label}
              </dt>
              <dd className="font-mono text-xl tabular-nums">{c.regions}</dd>
            </div>
          ))}
        </dl>

        {result.suggestedSeverity && (
          <div className="flex flex-col gap-1.5 rounded-lg border border-dashed border-border p-3" data-testid="results-suggestion">
            <div className="flex flex-wrap items-center gap-2">
              {result.suggestedSeverity.level ? (
                <SuggestedSeverityBadge severity={result.suggestedSeverity.level} />
              ) : (
                <span className="text-xs text-muted-foreground">No severity suggestion</span>
              )}
              <span className="font-mono text-[11px] text-muted-foreground">
                automatic · {result.suggestedSeverity.rule_version}
              </span>
            </div>
            <ul className="list-disc pl-5 text-xs text-muted-foreground">
              {result.suggestedSeverity.reasons.map((r) => (
                <li key={r}>{r}</li>
              ))}
            </ul>
            <p className="text-[11px] text-muted-foreground">Validate the severity manually in Review.</p>
          </div>
        )}

        <Separator />

        <table className="w-full text-xs" aria-label="Per-class statistics">
          <thead className="text-muted-foreground">
            <tr>
              <th className="pb-1 text-left font-normal">Class</th>
              <th className="pb-1 text-right font-normal">Pixels</th>
              <th className="pb-1 text-right font-normal">Share</th>
              <th className="pb-1 text-right font-normal" title="Mean class probability over its pixels">
                Confidence
              </th>
            </tr>
          </thead>
          <tbody className="font-mono tabular-nums">
            {result.classStats.map((s) => (
              <tr key={s.class_id}>
                <td className="py-0.5 font-sans">{labelForClass(s.class_name)}</td>
                <td className="py-0.5 text-right">{s.pixel_count.toLocaleString('en-US')}</td>
                <td className="py-0.5 text-right">{pct(s.pixel_ratio)}</td>
                <td className="py-0.5 text-right">{s.pixel_count ? pct(s.mean_confidence, 1) : '–'}</td>
              </tr>
            ))}
          </tbody>
        </table>

        <Separator />

        <dl className="grid grid-cols-2 gap-x-4 gap-y-1.5 text-xs">
          <dt className="text-muted-foreground">Image</dt>
          <dd className="text-right font-mono tabular-nums">
            {result.imageWidth}×{result.imageHeight}px
          </dd>
          <dt className="text-muted-foreground">Model inference</dt>
          <dd className="text-right font-mono tabular-nums" data-testid="inference-ms">
            {ms(result.inferenceMs)}
          </dd>
          <dt className="text-muted-foreground" title="decode + preprocess + inference + postprocess">
            Server total
          </dt>
          <dd className="text-right font-mono tabular-nums">{ms(result.serverMs)}</dd>
          <dt className="text-muted-foreground" title="Measured in the browser: upload, server work, response">
            Round trip
          </dt>
          <dd className="text-right font-mono tabular-nums">{ms(result.clientMs)}</dd>
          <dt className="text-muted-foreground">Breakdown</dt>
          <dd className="text-right font-mono text-[10px] tabular-nums text-muted-foreground">
            dec {ms(t.decode_ms)} · pre {ms(t.preprocess_ms)} · post {ms(t.postprocess_ms)}
          </dd>
          <dt className="text-muted-foreground">Model</dt>
          <dd className="truncate text-right font-mono" title={result.modelVersion}>
            {result.modelVersion}
          </dd>
        </dl>
      </CardContent>
    </Card>
  )
}
