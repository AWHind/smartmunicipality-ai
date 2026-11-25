'use client'

import { useEffect, useMemo, useState } from 'react'
import { useSWRConfig } from 'swr'
import { toast } from 'sonner'
import { Save, Sparkles } from 'lucide-react'
import { Sheet, SheetContent, SheetDescription, SheetFooter, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { Button } from '@/components/ui/button'
import { Separator } from '@/components/ui/separator'
import { Spinner } from '@/components/ui/spinner'
import { Textarea } from '@/components/ui/textarea'
import { Input } from '@/components/ui/input'
import { SeverityBadge, StatusBadge, SuggestedSeverityBadge } from '@/components/shared/badges'
import { AssignmentPanel } from '@/components/anomalies/assignment-panel'
import { NativeSelect, SEVERITY_OPTIONS, STATUS_OPTIONS } from '@/components/shared/native-select'
import { QueryState } from '@/components/shared/query-state'
import { DetectionOverlay } from '@/components/detection/detection-overlay'
import { formatDate } from '@/components/anomalies/anomalies-table'
import { useInspectionDetail } from '@/hooks/use-inspections'
import { describeApiError, inspectionsApi } from '@/lib/api/client'
import type { InspectionDetail, InspectionSeverity, InspectionStatus, InspectionUpdate } from '@/lib/api/types'
import { labelForClass } from '@/lib/detection-classes'
import { INSPECTIONS_CACHE_KEY } from '@/lib/inspections-cache'

const NONE = 'none'

function useAuthorizedImage(id: number | null) {
  const [image, setImage] = useState<{ id: number; url: string } | null>(null)
  const [failed, setFailed] = useState<number | null>(null)
  useEffect(() => {
    if (id === null) return
    const controller = new AbortController()
    let url: string | null = null
    inspectionsApi
      .image(id, controller.signal)
      .then((blob) => {
        url = URL.createObjectURL(blob)
        setImage({ id, url })
      })
      .catch(() => !controller.signal.aborted && setFailed(id))
    return () => {
      controller.abort()
      if (url) URL.revokeObjectURL(url)
    }
  }, [id])
  return { url: image && image.id === id ? image.url : null, failed: failed === id }
}

/** Automatic, explainable suggestion. Applying it only fills the form: "Save changes" validates it. */
function SuggestionBox({
  detail,
  onApply,
  applied,
}: {
  detail: InspectionDetail
  onApply: (level: InspectionSeverity) => void
  applied: boolean
}) {
  const s = detail.suggested_severity_detail
  if (!s) return null
  return (
    <div className="flex flex-col gap-2 rounded-lg border border-dashed border-border p-3" data-testid="severity-suggestion">
      <div className="flex flex-wrap items-center gap-2">
        <Sparkles className="size-3.5 text-muted-foreground" aria-hidden />
        {s.level ? (
          <SuggestedSeverityBadge severity={s.level} />
        ) : (
          <span className="text-xs text-muted-foreground">No suggestion</span>
        )}
        <span className="font-mono text-[11px] text-muted-foreground">automatic · rule {s.rule_version}</span>
        {s.level && (
          <Button size="sm" variant="ghost" className="ml-auto h-7" disabled={applied} onClick={() => onApply(s.level!)}>
            {applied ? 'Selected below' : 'Use suggestion'}
          </Button>
        )}
      </div>
      <ul className="list-disc pl-5 text-xs text-muted-foreground">
        {s.reasons.map((r) => (
          <li key={r}>{r}</li>
        ))}
      </ul>
      <p className="text-[11px] text-muted-foreground">
        Fixed thresholds on the saved model output, not calibrated on field data. The validated severity stays your manual
        choice.
      </p>
    </div>
  )
}

function ReviewForm({ detail }: { detail: InspectionDetail }) {
  const { mutate } = useSWRConfig()
  const [status, setStatus] = useState<InspectionStatus>(detail.status)
  const [severity, setSeverity] = useState<string>(detail.severity ?? NONE)
  const [notes, setNotes] = useState(detail.notes ?? '')
  const [comment, setComment] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const update: InspectionUpdate = {}
  if (status !== detail.status) update.status = status
  if ((severity === NONE ? null : severity) !== detail.severity) update.severity = severity === NONE ? null : (severity as InspectionSeverity)
  if ((notes.trim() || null) !== detail.notes) update.notes = notes.trim() || null
  const dirty = Object.keys(update).length > 0

  async function save() {
    if (!dirty || saving) return
    setSaving(true)
    setError(null)
    try {
      await inspectionsApi.update(detail.id, comment.trim() ? { ...update, comment: comment.trim() } : update)
      setComment('')
      await mutate((key) => Array.isArray(key) && key[0] === INSPECTIONS_CACHE_KEY)
      toast.success(`Inspection #${detail.id} updated`)
    } catch (e) {
      setError(describeApiError(e))
    } finally {
      setSaving(false)
    }
  }

  return (
    <section className="flex flex-col gap-3" aria-label="Manual review">
      <h3 className="text-sm font-medium">Review</h3>
      <SuggestionBox
        detail={detail}
        onApply={(level) => setSeverity(level)}
        applied={severity === detail.suggested_severity_detail?.level}
      />
      <div className="grid grid-cols-2 gap-3">
        <NativeSelect label="Status" hideLabel={false} value={status} onChange={(v) => setStatus(v as InspectionStatus)} options={STATUS_OPTIONS} />
        <NativeSelect
          label="Severity (manual)"
          hideLabel={false}
          value={severity}
          onChange={setSeverity}
          options={[{ value: NONE, label: 'Not assessed' }, ...SEVERITY_OPTIONS]}
        />
      </div>
      <label className="flex flex-col gap-1 text-xs text-muted-foreground">
        Notes
        <Textarea value={notes} onChange={(e) => setNotes(e.target.value)} maxLength={5000} rows={3} aria-label="Notes" />
      </label>
      <label className="flex flex-col gap-1 text-xs text-muted-foreground">
        Comment for the history (optional)
        <Input value={comment} onChange={(e) => setComment(e.target.value)} maxLength={1000} aria-label="History comment" />
      </label>
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
      <Button onClick={() => void save()} disabled={!dirty || saving} className="w-fit">
        {saving ? <Spinner data-icon="inline-start" /> : <Save data-icon="inline-start" aria-hidden />}
        {saving ? 'Saving…' : 'Save changes'}
      </Button>
    </section>
  )
}

/** Detail and manual review of one persisted inspection (only the owner can load it). */
export function InspectionDrawer({ id, onClose }: { id: number | null; onClose: () => void }) {
  const detail = useInspectionDetail(id)
  const d = detail.data && detail.data.id === id ? detail.data : undefined
  const image = useAuthorizedImage(id)
  const detections = useMemo(
    () =>
      (d?.regions ?? []).map((r) => {
        const [x1, y1, x2, y2] = r.bbox
        const w = d!.image_width
        const h = d!.image_height
        return {
          id: `r-${r.id}`,
          classId: r.class_id,
          label: r.class_name,
          confidence: r.confidence,
          bbox: r.bbox,
          box: { x: x1 / w, y: y1 / h, w: (x2 - x1) / w, h: (y2 - y1) / h },
          mask: r.mask.map(([x, y]) => ({ x: x / w, y: y / h })),
          areaRatio: r.area_ratio,
        }
      }),
    [d],
  )

  return (
    <Sheet open={id !== null} onOpenChange={(open) => !open && onClose()}>
      <SheetContent side="right" className="w-full gap-0 overflow-y-auto sm:max-w-xl" data-testid="inspection-drawer">
        <SheetHeader className="border-b border-border">
          <p className="font-mono text-xs text-muted-foreground">Inspection #{id}</p>
          <SheetTitle className="text-lg">{d?.original_filename ?? 'Inspection'}</SheetTitle>
          <SheetDescription>Saved model result and your manual review.</SheetDescription>
          {d && (
            <div className="flex flex-wrap items-center gap-2 pt-1">
              <StatusBadge status={d.status} />
              {d.severity && <SeverityBadge severity={d.severity} />}
              {!d.severity && d.suggested_severity && <SuggestedSeverityBadge severity={d.suggested_severity} />}
            </div>
          )}
        </SheetHeader>
        <div className="flex flex-col gap-6 p-4">
          <QueryState
            ready={detail.ready}
            userId={detail.userId}
            error={detail.error}
            isLoading={detail.isLoading || !d}
            onRetry={() => void detail.mutate()}
            label="the inspection"
          >
            {d && (
              <>
                <section className="flex flex-col gap-2">
                  {image.url ? (
                    <DetectionOverlay
                      src={image.url}
                      alt={`Inspection ${d.id}`}
                      detections={detections}
                      width={d.image_width}
                      height={d.image_height}
                      showMasks
                      showLabels={false}
                    />
                  ) : (
                    <div className="flex aspect-video items-center justify-center rounded-lg bg-muted text-sm text-muted-foreground">
                      {image.failed ? 'Image unavailable' : <Spinner />}
                    </div>
                  )}
                  <p className="text-xs text-muted-foreground">
                    {d.region_count} region{d.region_count === 1 ? '' : 's'} segmented by {d.model_version}. Regions are model
                    output, not confirmed defects.
                  </p>
                </section>
                <dl className="grid grid-cols-2 gap-x-4 gap-y-1.5 text-sm">
                  {d.class_stats
                    .filter((c) => c.class_name !== 'background')
                    .map((c) => (
                      <div key={c.class_id} className="contents">
                        <dt className="text-muted-foreground">{labelForClass(c.class_name)}</dt>
                        <dd className="font-mono text-xs">
                          {d.regions_by_class[c.class_name] ?? 0} regions · {(c.pixel_ratio * 100).toFixed(2)}% of pixels
                        </dd>
                      </div>
                    ))}
                  <dt className="text-muted-foreground">Image</dt>
                  <dd className="font-mono text-xs">
                    {d.image_width}×{d.image_height}px
                  </dd>
                  <dt className="text-muted-foreground">Inference</dt>
                  <dd className="font-mono text-xs">{Math.round(d.inference_ms)} ms</dd>
                  <dt className="text-muted-foreground">Location</dt>
                  <dd className="font-mono text-xs">
                    {d.location ? `${d.location.latitude.toFixed(5)}, ${d.location.longitude.toFixed(5)} (EXIF)` : 'Not available'}
                  </dd>
                  <dt className="text-muted-foreground">Created</dt>
                  <dd className="text-xs">{formatDate(d.created_at)} UTC</dd>
                </dl>
                <Separator />
                <ReviewForm key={`${d.id}-${d.updated_at}`} detail={d} />
                <Separator />
                <AssignmentPanel key={`a-${d.id}-${d.updated_at}-${d.assignment?.team_id ?? 0}`} detail={d} />
                <Separator />
                <section className="flex flex-col gap-2" aria-label="History">
                  <h3 className="text-sm font-medium">History</h3>
                  {d.history.length === 0 ? (
                    <p className="text-xs text-muted-foreground">No manual change yet.</p>
                  ) : (
                    <ol className="flex flex-col gap-1.5 text-xs">
                      {d.history
                        .slice()
                        .reverse()
                        .map((h, i) => (
                          <li key={i} className="rounded-md bg-muted/50 px-2 py-1.5" data-testid="history-entry">
                            <span className="font-medium">{h.field}</span>: {h.old_value ?? '–'} → {h.new_value ?? '–'}
                            {h.comment ? ` · “${h.comment}”` : ''}
                            <span className="block text-muted-foreground">{formatDate(h.changed_at)} UTC</span>
                          </li>
                        ))}
                    </ol>
                  )}
                </section>
              </>
            )}
          </QueryState>
        </div>
        <SheetFooter className="border-t border-border">
          <Button variant="outline" onClick={onClose}>
            Close
          </Button>
        </SheetFooter>
      </SheetContent>
    </Sheet>
  )
}
