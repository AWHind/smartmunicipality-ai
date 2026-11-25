'use client'

import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useSWRConfig } from 'swr'
import { toast } from 'sonner'
import { AlertCircle, AlertTriangle, CircleCheck, Download, ImageOff, ImageUp, Info, MapPin, RefreshCw, RotateCcw, ScanSearch, Server } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Slider } from '@/components/ui/slider'
import { Switch } from '@/components/ui/switch'
import { Checkbox } from '@/components/ui/checkbox'
import { Label } from '@/components/ui/label'
import { Separator } from '@/components/ui/separator'
import { Spinner } from '@/components/ui/spinner'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from '@/components/ui/empty'
import { useApiStatus, useModelMetadata } from '@/hooks/use-api-status'
import { analyzeAndSaveRoadImage, describeApiError, inspectionsApi, isApiConfigured } from '@/lib/api/client'
import type { AnalysisResult, RGB } from '@/lib/api/types'
import { colorForLabel, labelForClass, roadClassesFrom } from '@/lib/detection-classes'
import type { SampleImage } from '@/lib/samples'
import { FallbackImg } from '@/components/shared/fallback-image'
import { INSPECTIONS_CACHE_KEY } from '@/lib/inspections-cache'
import { readGpsFromFile, type GpsCoordinates } from '@/lib/exif-gps'
import { ACCEPTED_IMAGE_TYPES, formatBytes, maxUploadBytes, validateImageFile } from '@/lib/image-validation'
import { cn } from '@/lib/utils'
import { DetectionOverlay } from './detection-overlay'
import { MaskView } from './mask-view'
import { ResultsPanel } from './results-panel'

type Source = {
  kind: 'upload' | 'sample'
  file: File
  url: string
  width: number
  height: number
  title: string
}

type ViewMode = 'overlay' | 'annotated' | 'mask' | 'compare'

const GPS_MESSAGE: Record<NonNullable<AnalysisResult['gpsStatus']>, string> = {
  not_requested: '',
  stored: 'GPS position saved from the photo EXIF data',
  not_in_image: 'This photo has no GPS EXIF data: no position saved',
  storage_unavailable: 'GPS positions cannot be saved yet (database migration 3 pending)',
  existing: 'Existing inspection returned unchanged: its position was not modified',
}

const FALLBACK_PALETTE: RGB[] = [
  [0, 0, 0],
  [255, 200, 0],
  [255, 0, 0],
]

function loadDimensions(url: string): Promise<{ width: number; height: number }> {
  return new Promise((resolve, reject) => {
    const img = new Image()
    img.onload = () => resolve({ width: img.naturalWidth, height: img.naturalHeight })
    img.onerror = () => reject(new Error('Could not read this image.'))
    img.src = url
  })
}

/**
 * Road segmentation workspace: upload → ONE authenticated POST /inspections (real inference +
 * persistence) → regions, statistics, stored mask. Nothing is kept in localStorage.
 */
export function DetectionWorkspace({ samples = [] }: { samples?: SampleImage[] }) {
  const inputRef = useRef<HTMLInputElement>(null)
  const requestRef = useRef<AbortController | null>(null)
  const pendingRef = useRef(false)
  const [source, setSource] = useState<Source | null>(null)
  const [result, setResult] = useState<AnalysisResult | null>(null)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [threshold, setThreshold] = useState(0)
  const [hidden, setHidden] = useState<Set<string>>(new Set())
  const [showMasks, setShowMasks] = useState(true)
  const [showBoxes, setShowBoxes] = useState(true)
  const [showLabels, setShowLabels] = useState(true)
  const [view, setView] = useState<ViewMode>('overlay')
  const [hoverId, setHoverId] = useState<string>()
  const [dragging, setDragging] = useState(false)
  const [mask, setMask] = useState<{ id: number; url: string } | null>(null)
  const [storeGps, setStoreGps] = useState(false)
  /** Local EXIF check of the selected file (informative; the API decides what is stored). */
  const [gpsCheck, setGpsCheck] = useState<{ url: string; coords: GpsCoordinates | null } | null>(null)
  const [maskError, setMaskError] = useState<{ id: number; message: string } | null>(null)
  /** Annotated PNG rendered by the API from the stored image + mask (GET /inspections/{id}/annotated). */
  const [annotatedImg, setAnnotatedImg] = useState<{ id: number; url: string } | null>(null)
  const [annotatedError, setAnnotatedError] = useState<{ id: number; message: string } | null>(null)
  const { mutate } = useSWRConfig()

  const configured = isApiConfigured()
  const { state: apiState, health } = useApiStatus()
  const { data: metadata } = useModelMetadata()
  const classes = useMemo(() => roadClassesFrom(metadata), [metadata])
  const palette = useMemo<RGB[]>(
    () => (metadata?.classes?.length ? metadata.classes.map((c) => metadata.colors?.[c] ?? [255, 0, 255]) : FALLBACK_PALETTE),
    [metadata],
  )

  const sourceUrl = source?.url
  useEffect(() => () => void (sourceUrl && URL.revokeObjectURL(sourceUrl)), [sourceUrl])

  // Read the GPS EXIF block in the browser as soon as an image is selected (nothing is uploaded).
  const sourceFile = source?.file
  useEffect(() => {
    if (!sourceFile || !sourceUrl) return
    let active = true
    void readGpsFromFile(sourceFile).then((coords) => active && setGpsCheck({ url: sourceUrl, coords }))
    return () => {
      active = false
    }
  }, [sourceFile, sourceUrl])
  const localGps = gpsCheck && gpsCheck.url === sourceUrl ? gpsCheck : null
  useEffect(() => () => requestRef.current?.abort(), [])
  const maskUrl = mask?.url
  useEffect(() => () => void (maskUrl && URL.revokeObjectURL(maskUrl)), [maskUrl])

  const annotatedUrl = annotatedImg?.url
  useEffect(() => () => void (annotatedUrl && URL.revokeObjectURL(annotatedUrl)), [annotatedUrl])

  // Stored mask / annotated render (no new inference) are fetched only when a view needs them.
  const inspectionId = result?.inspectionId
  const annotatedSupported = health?.features?.annotated_images !== false
  const annotatedFailed = annotatedError !== null && annotatedError.id === inspectionId
  const needsAnnotated =
    (view === 'annotated' || view === 'compare') && !result?.annotatedPng && annotatedSupported && !annotatedFailed
  const needsMask = view === 'mask' || (view === 'compare' && !result?.annotatedPng && (!annotatedSupported || annotatedFailed))
  useEffect(() => {
    if (!needsAnnotated || inspectionId === undefined || annotatedImg?.id === inspectionId) return
    const controller = new AbortController()
    inspectionsApi
      .annotated(inspectionId, controller.signal)
      .then((blob) => setAnnotatedImg({ id: inspectionId, url: URL.createObjectURL(blob) }))
      .catch((e) => {
        if (!controller.signal.aborted) setAnnotatedError({ id: inspectionId, message: describeApiError(e) })
      })
    return () => controller.abort()
  }, [needsAnnotated, inspectionId, annotatedImg?.id])
  useEffect(() => {
    if (!needsMask || inspectionId === undefined || mask?.id === inspectionId) return
    const controller = new AbortController()
    inspectionsApi
      .mask(inspectionId, controller.signal)
      .then((blob) => setMask({ id: inspectionId, url: URL.createObjectURL(blob) }))
      .catch((e) => {
        if (!controller.signal.aborted) setMaskError({ id: inspectionId, message: describeApiError(e) })
      })
    return () => controller.abort()
  }, [needsMask, inspectionId, mask?.id])

  const visible = useMemo(
    () => (result?.detections ?? []).filter((d) => d.confidence >= threshold && !hidden.has(d.label)),
    [result, threshold, hidden],
  )

  const cancelRequest = useCallback(() => {
    requestRef.current?.abort()
    requestRef.current = null
    pendingRef.current = false
    setPending(false)
  }, [])

  function clearResult() {
    setResult(null)
    setMask(null)
    setMaskError(null)
    setAnnotatedImg(null)
    setAnnotatedError(null)
    setError(null)
    setHoverId(undefined)
    setView('overlay')
  }

  async function selectFile(file: File | undefined, kind: Source['kind'] = 'upload', title = file?.name ?? '') {
    if (!file) return
    const check = validateImageFile(file)
    if (!check.ok) {
      toast.error(check.reason)
      return
    }
    const url = URL.createObjectURL(file)
    try {
      const { width, height } = await loadDimensions(url)
      cancelRequest()
      clearResult()
      setSource({ kind, file, url, width, height, title })
    } catch {
      URL.revokeObjectURL(url)
      toast.error('Could not read this image. The file may be corrupted.')
    }
  }

  async function selectSample(sample: SampleImage) {
    try {
      const res = await fetch(sample.src)
      if (!res.ok) throw new Error()
      const blob = await res.blob()
      const name = sample.src.split('/').pop() ?? `${sample.id}.png`
      await selectFile(new File([blob], name, { type: blob.type || 'image/png' }), 'sample', sample.title)
    } catch {
      toast.error('Could not load this sample image.')
    }
  }

  function removeImage() {
    cancelRequest()
    clearResult()
    setSource(null)
  }

  async function analyze() {
    if (!source || pendingRef.current) return
    if (!configured) {
      setError('No inference API is configured. Set NEXT_PUBLIC_API_BASE_URL (e.g. http://localhost:8000) and rebuild.')
      return
    }
    pendingRef.current = true
    const controller = new AbortController()
    requestRef.current = controller
    setPending(true)
    setError(null)
    try {
      const res = await analyzeAndSaveRoadImage(source.file, controller.signal, { storeGps })
      if (controller.signal.aborted) return
      setMask(null)
      setAnnotatedImg(null)
      setAnnotatedError(null)
      setResult(res)
      setView('overlay')
      void mutate((key) => Array.isArray(key) && key[0] === INSPECTIONS_CACHE_KEY)
      const regions = `${res.detections.length} region${res.detections.length === 1 ? '' : 's'}`
      if (res.deduplicated) toast.info(`Already analysed: inspection #${res.inspectionId} (${regions}) was reused.`)
      else toast.success(`Saved as inspection #${res.inspectionId} · ${regions} segmented`)
    } catch (e) {
      if (controller.signal.aborted || (e instanceof DOMException && e.name === 'AbortError')) return
      setResult(null)
      setError(describeApiError(e))
    } finally {
      if (requestRef.current === controller) {
        requestRef.current = null
        pendingRef.current = false
        setPending(false)
      }
    }
  }

  function exportJson() {
    if (!result || !source) return
    const { maskPng: _mask, annotatedPng: _annotated, ...rest } = result
    void _mask
    void _annotated
    const payload = { file: source.file.name, analyzedWith: 'POST /inspections', inspectionId: result.inspectionId, ...rest }
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' })
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = `${source.file.name.replace(/\.[^.]+$/, '')}-road-segmentation.json`
    a.click()
    URL.revokeObjectURL(a.href)
  }

  async function downloadMask() {
    if (!result?.inspectionId || !source) return
    try {
      const blob = await inspectionsApi.mask(result.inspectionId)
      const a = document.createElement('a')
      a.href = URL.createObjectURL(blob)
      a.download = source.file.name.replace(/.[^.]+$/, '') + '-mask.png'
      a.click()
      URL.revokeObjectURL(a.href)
    } catch (e) {
      toast.error(describeApiError(e))
    }
  }

  const counts = classes.map((c) => ({ ...c, count: visible.filter((d) => d.label === c.id).length }))
  const status = !source ? 'empty' : pending ? 'loading' : error ? 'error' : result ? 'success' : 'ready'
  const dims = result ?? (source ? { imageWidth: source.width, imageHeight: source.height } : null)

  const original = source && dims && (
    <DetectionOverlay
      src={source.url}
      alt={`Original image: ${source.title}`}
      detections={view === 'overlay' ? visible : []}
      width={dims.imageWidth}
      height={dims.imageHeight}
      classes={classes}
      showMasks={showMasks}
      showBoxes={showBoxes}
      showLabels={showLabels && view === 'overlay'}
      highlightId={hoverId}
      onHover={setHoverId}
    />
  )
  const maskSrc = result?.maskPng ?? (mask && mask.id === result?.inspectionId ? mask.url : undefined)
  const maskPanel =
    result &&
    (maskSrc ? (
      <MaskView
        maskPng={maskSrc}
        palette={palette}
        width={result.imageWidth}
        height={result.imageHeight}
        label="Class mask stored for this inspection"
      />
    ) : (
      <div
        role="status"
        className="flex w-full items-center justify-center gap-2 rounded-lg bg-muted text-sm text-muted-foreground"
        style={{ aspectRatio: `${result.imageWidth} / ${result.imageHeight}` }}
      >
        {maskError && maskError.id === result.inspectionId ? (
          <span className="px-4 text-center text-destructive">{maskError.message}</span>
        ) : (
          <>
            <Spinner /> Loading stored mask…
          </>
        )}
      </div>
    ))
  const annotatedSrc =
    result?.annotatedPng ?? (annotatedImg && annotatedImg.id === result?.inspectionId ? annotatedImg.url : undefined)
  const annotatedAvailable = Boolean(result?.annotatedPng) || (result?.inspectionId !== undefined && annotatedSupported)
  const annotated = result && annotatedSrc && (
    <div className="relative w-full overflow-hidden rounded-lg bg-forest" style={{ aspectRatio: `${result.imageWidth} / ${result.imageHeight}` }}>
      {/* eslint-disable-next-line @next/next/no-img-element -- blob/data URL of the PNG rendered by the API */}
      <img src={annotatedSrc} alt="Image annotated by the API" className="absolute inset-0 size-full object-cover" />
    </div>
  )
  const annotatedPanel =
    annotated ||
    (result && (
      <div
        role="status"
        className="flex w-full items-center justify-center gap-2 rounded-lg bg-muted text-sm text-muted-foreground"
        style={{ aspectRatio: `${result.imageWidth} / ${result.imageHeight}` }}
      >
        {annotatedFailed ? (
          <span className="px-4 text-center text-destructive">{annotatedError!.message}</span>
        ) : (
          <>
            <Spinner /> Rendering annotated image…
          </>
        )}
      </div>
    ))

  return (
    <div className="grid gap-6 xl:grid-cols-[1fr_360px]" data-status={status}>
      <div className="flex min-w-0 flex-col gap-6">
        {!configured && (
          <Alert>
            <Server aria-hidden />
            <AlertTitle>Inference API not configured</AlertTitle>
            <AlertDescription>
              Set <code className="font-mono">NEXT_PUBLIC_API_BASE_URL</code> (for example{' '}
              <code className="font-mono">http://localhost:8000</code>) to run real segmentations.
            </AlertDescription>
          </Alert>
        )}
        {configured && apiState === 'offline' && (
          <Alert variant="destructive">
            <AlertCircle aria-hidden />
            <AlertTitle>Inference API unreachable</AlertTitle>
            <AlertDescription>The backend did not answer /health. Start it, then retry the analysis.</AlertDescription>
          </Alert>
        )}
        {configured && apiState === 'degraded' && (
          <Alert variant="destructive">
            <AlertCircle aria-hidden />
            <AlertTitle>Model not loaded</AlertTitle>
            <AlertDescription>
              The API is running but its model is unavailable{health?.load_error ? `: ${health.load_error}` : '.'}
            </AlertDescription>
          </Alert>
        )}

        <Card>
          <CardHeader>
            <CardTitle className="truncate">{source ? source.title : 'No image selected'}</CardTitle>
            <CardDescription>
              {status === 'success' && result
                ? `${visible.length} of ${result.detections.length} regions shown · ${result.imageWidth}×${result.imageHeight}px`
                : source
                  ? `${source.width}×${source.height}px · ${formatBytes(source.file.size)} · ready to analyze`
                  : 'Upload a road image or pick an illustration, then run the analysis.'}
            </CardDescription>
            {result && (
              <CardAction>
                <span
                  data-testid="saved-badge"
                  className="rounded-full bg-secondary px-2 py-0.5 font-mono text-[11px] text-secondary-foreground"
                >
                  {result.inspectionId !== undefined
                    ? `Saved #${result.inspectionId}${result.deduplicated ? ' (existing)' : ''} · ${result.modelVersion}`
                    : `Live · ${result.modelVersion}`}
                </span>
              </CardAction>
            )}
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            {result && (
              <Tabs value={view} onValueChange={(v) => setView(v as ViewMode)}>
                <TabsList aria-label="Result view">
                  <TabsTrigger value="overlay">Regions</TabsTrigger>
                  <TabsTrigger
                    value="annotated"
                    disabled={!annotatedAvailable}
                    title={annotatedAvailable ? undefined : 'The API cannot render annotated images right now (model not loaded)'}
                  >
                    Annotated
                  </TabsTrigger>
                  <TabsTrigger value="mask">Mask</TabsTrigger>
                  <TabsTrigger value="compare">
                    Compare
                  </TabsTrigger>
                </TabsList>
              </Tabs>
            )}

            <div className="relative">
              {!source ? (
                <button
                  type="button"
                  onClick={() => inputRef.current?.click()}
                  className="flex aspect-[16/9] w-full flex-col items-center justify-center gap-2 rounded-lg border-2 border-dashed border-border bg-muted/40 text-sm text-muted-foreground outline-none transition-colors hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50"
                >
                  <ImageUp className="size-6" aria-hidden />
                  Select a road image to analyze
                  <span className="font-mono text-xs">JPG · PNG · WebP · max {Math.round(maxUploadBytes() / (1024 * 1024))} MB</span>
                </button>
              ) : view === 'annotated' && result && annotatedAvailable ? (
                annotatedPanel
              ) : view === 'mask' && result ? (
                maskPanel
              ) : view === 'compare' && result ? (
                <div className="grid gap-3 sm:grid-cols-2">
                  <figure className="flex flex-col gap-1.5">
                    {original}
                    <figcaption className="text-xs text-muted-foreground">Original</figcaption>
                  </figure>
                  <figure className="flex flex-col gap-1.5">
                    {needsMask ? maskPanel : annotatedPanel}
                    <figcaption className="text-xs text-muted-foreground">
                      {needsMask ? 'Stored class mask' : 'Segmentation (server overlay of the stored mask)'}
                    </figcaption>
                  </figure>
                </div>
              ) : (
                original
              )}
              {pending && (
                <div
                  role="status"
                  className="absolute inset-0 flex items-center justify-center rounded-lg bg-forest/55 backdrop-blur-[2px]"
                >
                  <div className="flex items-center gap-3 rounded-full bg-card px-4 py-2 text-sm font-medium">
                    <Spinner />
                    Running segmentation…
                  </div>
                  <div aria-hidden className="pointer-events-none absolute inset-0 overflow-hidden rounded-lg">
                    <div className="h-full w-full animate-scan">
                      <div className="h-0.5 w-full bg-brand" />
                    </div>
                  </div>
                </div>
              )}
            </div>

            {result && view !== 'overlay' && view !== 'compare' && (
              <p className="flex items-center gap-2 text-xs text-muted-foreground">
                <span aria-hidden className="size-2.5 rounded-sm bg-black ring-1 ring-border" /> background
                {classes.map((c) => (
                  <span key={c.id} className="inline-flex items-center gap-1.5">
                    <span aria-hidden className="size-2.5 rounded-sm" style={{ backgroundColor: c.color }} />
                    {c.label.toLowerCase()}
                  </span>
                ))}
              </p>
            )}

            {result?.gpsStatus && result.gpsStatus !== 'not_requested' && (
              <p className="flex items-center gap-2 text-xs text-muted-foreground" data-testid="gps-status">
                <MapPin className="size-3.5 shrink-0" aria-hidden />
                {GPS_MESSAGE[result.gpsStatus]}
                {result.location && ` (${result.location.latitude.toFixed(5)}, ${result.location.longitude.toFixed(5)})`}
              </p>
            )}

            {error && (
              <Alert variant="destructive">
                <AlertCircle aria-hidden />
                <AlertTitle>Analysis failed</AlertTitle>
                <AlertDescription>{error}</AlertDescription>
              </Alert>
            )}

            <label className="flex items-center gap-2 text-sm">
              <Checkbox
                checked={storeGps}
                onCheckedChange={(v) => setStoreGps(Boolean(v))}
                disabled={pending}
                aria-label="Save photo GPS location (EXIF), if present"
              />
              Save photo GPS location (EXIF), if present
              <span className="text-xs text-muted-foreground">· shown on your map only; never estimated</span>
            </label>
            {storeGps && source && (
              <div aria-live="polite" data-testid="gps-precheck">
                {!localGps ? (
                  <p className="flex items-center gap-2 text-xs text-muted-foreground">
                    <Spinner /> Checking the photo for GPS EXIF data…
                  </p>
                ) : localGps.coords ? (
                  <p className="flex items-center gap-2 text-xs text-brand-dark" data-gps="found">
                    <CircleCheck className="size-3.5 shrink-0" aria-hidden />
                    GPS coordinates detected.
                    <span className="font-mono text-muted-foreground">
                      ({localGps.coords.latitude.toFixed(5)}, {localGps.coords.longitude.toFixed(5)})
                    </span>
                  </p>
                ) : (
                  <p className="flex items-center gap-2 text-xs text-warning-foreground" data-gps="missing">
                    <AlertTriangle className="size-3.5 shrink-0" aria-hidden />
                    No GPS EXIF data found in this image. Its location will not appear on the City Map.
                  </p>
                )}
              </div>
            )}

            <div className="flex flex-wrap items-center gap-2">
              <Button onClick={analyze} disabled={!source || pending || !configured}>
                {pending ? <Spinner data-icon="inline-start" /> : <ScanSearch data-icon="inline-start" aria-hidden />}
                {pending ? 'Analyzing…' : error ? 'Retry analysis' : result ? 'Analyze again' : 'Analyze image'}
              </Button>
              <Button variant="outline" onClick={() => inputRef.current?.click()} disabled={pending}>
                {source ? <RefreshCw data-icon="inline-start" aria-hidden /> : <ImageUp data-icon="inline-start" aria-hidden />}
                {source ? 'Replace image' : 'Upload image'}
              </Button>
              {pending ? (
                <Button variant="ghost" onClick={cancelRequest}>
                  Cancel
                </Button>
              ) : (
                <Button variant="ghost" onClick={removeImage} disabled={!source}>
                  <ImageOff data-icon="inline-start" aria-hidden />
                  Remove image
                </Button>
              )}
              <Button variant="ghost" onClick={clearResult} disabled={(!result && !error) || pending}>
                <RotateCcw data-icon="inline-start" aria-hidden />
                Clear result
              </Button>
              <div className="flex gap-2 sm:ml-auto">
                <Button variant="ghost" onClick={() => void downloadMask()} disabled={result?.inspectionId === undefined}>
                  <Download data-icon="inline-start" aria-hidden />
                  Mask PNG
                </Button>
                <Button variant="ghost" onClick={exportJson} disabled={!result}>
                  <Download data-icon="inline-start" aria-hidden />
                  JSON
                </Button>
              </div>
            </div>
          </CardContent>
        </Card>

        <div
          onDragOver={(e) => {
            e.preventDefault()
            setDragging(true)
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault()
            setDragging(false)
            if (!pending) void selectFile(e.dataTransfer.files[0])
          }}
          className={cn(
            'flex flex-col gap-4 rounded-xl border border-dashed border-border bg-card p-4 transition-colors',
            dragging && 'border-brand bg-secondary',
          )}
        >
          <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-sm font-medium">Drop an image here, or pick an illustration</p>
            <p className="font-mono text-xs text-muted-foreground">
              JPG · PNG · WebP · max {Math.round(maxUploadBytes() / (1024 * 1024))} MB
            </p>
          </div>
          <input
            ref={inputRef}
            type="file"
            accept={ACCEPTED_IMAGE_TYPES.join(',')}
            className="sr-only"
            aria-label="Upload image for analysis"
            data-testid="file-input"
            onChange={(e) => {
              void selectFile(e.target.files?.[0])
              e.target.value = ''
            }}
          />
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {samples.map((s) => {
              const active = source?.kind === 'sample' && source.title === s.title
              return (
                <button
                  key={s.id}
                  type="button"
                  disabled={pending}
                  onClick={() => void selectSample(s)}
                  aria-pressed={active}
                  className={cn(
                    'group relative overflow-hidden rounded-lg border-2 text-left outline-none transition-colors focus-visible:ring-3 focus-visible:ring-ring/50 disabled:opacity-60',
                    active ? 'border-brand' : 'border-transparent hover:border-border',
                  )}
                >
                  <FallbackImg src={s.src || '/placeholder.svg'} alt="" className="aspect-[4/3] w-full object-cover" />
                  <span className="absolute inset-x-0 bottom-0 truncate bg-forest/80 px-2 py-1 font-mono text-[10px] text-forest-foreground">
                    {s.title}
                  </span>
                </button>
              )
            })}
            <button
              type="button"
              disabled={pending}
              onClick={() => inputRef.current?.click()}
              className={cn(
                'flex aspect-[4/3] flex-col items-center justify-center gap-1.5 rounded-lg border-2 text-xs text-muted-foreground outline-none transition-colors hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50 disabled:opacity-60',
                source?.kind === 'upload' ? 'border-brand text-foreground' : 'border-dashed border-border',
              )}
            >
              <ImageUp className="size-5" aria-hidden />
              {source?.kind === 'upload' ? 'Your upload' : 'Your image'}
            </button>
          </div>
          <p className="flex items-start gap-2 text-xs leading-relaxed text-muted-foreground">
            <Info className="mt-0.5 size-3.5 shrink-0" aria-hidden />
            Illustrations are generated artwork, not dataset images. Every result shown here is a real prediction
            returned by the API; nothing is precomputed.
          </p>
        </div>
      </div>

      <aside className="flex flex-col gap-6" aria-label="Segmentation controls and results">
        {result && <ResultsPanel result={result} classes={classes} />}

        <Card>
          <CardHeader>
            <CardTitle>Display</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-5">
            <div className="flex flex-col gap-3">
              <div className="flex items-center justify-between">
                <Label id="threshold-label">Minimum region confidence</Label>
                <span className="font-mono text-sm tabular-nums">{Math.round(threshold * 100)}%</span>
              </div>
              <Slider
                aria-labelledby="threshold-label"
                min={0}
                max={1}
                step={0.01}
                value={[threshold]}
                onValueChange={(v) => setThreshold(Array.isArray(v) ? v[0] : v)}
              />
            </div>
            <Separator />
            <div className="flex items-center justify-between">
              <Label htmlFor="toggle-masks">Contours</Label>
              <Switch id="toggle-masks" checked={showMasks} onCheckedChange={setShowMasks} />
            </div>
            <div className="flex items-center justify-between">
              <Label htmlFor="toggle-boxes">Bounding boxes</Label>
              <Switch id="toggle-boxes" checked={showBoxes} onCheckedChange={setShowBoxes} />
            </div>
            <div className="flex items-center justify-between">
              <Label htmlFor="toggle-labels">Labels</Label>
              <Switch id="toggle-labels" checked={showLabels} onCheckedChange={setShowLabels} />
            </div>
            <Separator />
            <fieldset className="flex flex-col gap-2.5">
              <legend className="pb-2 text-sm font-medium">Classes</legend>
              {counts.map((c) => (
                <div key={c.id} className="flex items-center gap-2.5">
                  <Checkbox
                    id={`cls-${c.id}`}
                    checked={!hidden.has(c.id)}
                    onCheckedChange={(checked) =>
                      setHidden((prev) => {
                        const next = new Set(prev)
                        if (checked) next.delete(c.id)
                        else next.add(c.id)
                        return next
                      })
                    }
                  />
                  <span aria-hidden className="size-2.5 rounded-sm" style={{ backgroundColor: c.color }} />
                  <Label htmlFor={`cls-${c.id}`} className="flex-1 font-normal">
                    {c.label}
                  </Label>
                  <span className="font-mono text-xs tabular-nums text-muted-foreground">{result ? c.count : '–'}</span>
                </div>
              ))}
            </fieldset>
          </CardContent>
        </Card>

        <Card className="min-h-64">
          <CardHeader>
            <CardTitle>Segmented regions</CardTitle>
            <CardDescription>Hover a row to highlight it on the image</CardDescription>
          </CardHeader>
          <CardContent>
            {visible.length === 0 ? (
              <Empty className="border-0 p-4">
                <EmptyHeader>
                  <EmptyMedia variant="icon">
                    <ScanSearch aria-hidden />
                  </EmptyMedia>
                  <EmptyTitle>
                    {result ? (result.detections.length ? 'Nothing above threshold' : 'No region segmented') : 'No analysis yet'}
                  </EmptyTitle>
                  <EmptyDescription>
                    {result
                      ? result.detections.length
                        ? 'Lower the threshold or re-enable classes.'
                        : 'The model found no crack or pothole region in this image.'
                      : 'Run the analysis to list regions.'}
                  </EmptyDescription>
                </EmptyHeader>
              </Empty>
            ) : (
              <ul className="flex max-h-[28rem] flex-col gap-1 overflow-y-auto" aria-label="Segmented regions">
                {visible
                  .slice()
                  .sort((a, b) => b.confidence - a.confidence)
                  .map((d) => {
                    const [x1, y1, x2, y2] = d.bbox
                    return (
                      <li
                        key={d.id}
                        onMouseEnter={() => setHoverId(d.id)}
                        onMouseLeave={() => setHoverId(undefined)}
                        className={cn('flex items-center gap-3 rounded-md px-2 py-2 transition-colors', hoverId === d.id && 'bg-muted')}
                      >
                        <span
                          aria-hidden
                          className="size-2.5 shrink-0 rounded-sm"
                          style={{ backgroundColor: colorForLabel(d.label, classes) }}
                        />
                        <span className="flex min-w-0 flex-1 flex-col">
                          <span className="truncate text-sm">{labelForClass(d.label)}</span>
                          <span className="font-mono text-[10px] tabular-nums text-muted-foreground">
                            x{Math.round(x1)} y{Math.round(y1)} · {Math.round(x2 - x1)}×{Math.round(y2 - y1)}px ·{' '}
                            {(d.areaRatio * 100).toFixed(2)}% · {d.mask?.length ?? 0} pts
                          </span>
                        </span>
                        <span className="font-mono text-xs tabular-nums text-muted-foreground" title="Mean class probability over the region">
                          {(d.confidence * 100).toFixed(0)}%
                        </span>
                      </li>
                    )
                  })}
              </ul>
            )}
          </CardContent>
        </Card>
      </aside>
    </div>
  )
}
