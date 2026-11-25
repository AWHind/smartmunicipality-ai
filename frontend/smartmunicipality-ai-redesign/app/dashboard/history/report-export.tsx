'use client'

import { useEffect, useMemo, useState } from 'react'
import Link from 'next/link'
import useSWR from 'swr'
import { AlertCircle, ChevronLeft, ChevronRight, Download, History, RefreshCw, Trash2 } from 'lucide-react'
import { toast } from 'sonner'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Empty, EmptyContent, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from '@/components/ui/empty'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useAuthUserId } from '@/hooks/use-auth-user'
import { ApiError, describeApiError, inspectionsApi } from '@/lib/api/client'
import type { InspectionListQuery, InspectionSeverity, InspectionStatus, InspectionSummary } from '@/lib/api/types'
import { ALL, CLASS_OPTIONS, NativeSelect, SEVERITY_OPTIONS, STATUS_OPTIONS } from '@/components/shared/native-select'
import { Input } from '@/components/ui/input'
import { ROAD_CLASSES, labelForClass } from '@/lib/detection-classes'
import { clearHistory, historyToCsv, useHistory } from '@/lib/history'
import { inspectionsKey, inspectionsToCsv } from '@/lib/inspections-cache'

const CLASS_IDS = ROAD_CLASSES.map((c) => c.id)
const PAGE_SIZES = [10, 20, 50] as const
const EXPORT_PAGE_SIZE = 100
const EXPORT_MAX_PAGES = 50

function formatTime(iso: string) {
  return new Date(iso).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' })
}

function download(content: string, name: string) {
  const url = URL.createObjectURL(new Blob([content], { type: 'text/csv;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = name
  link.click()
  URL.revokeObjectURL(url)
}

/** Persisted inspections of the signed-in user (GET /inspections, authenticated, paginated). */
export function AnalysisHistory() {
  const { userId, ready } = useAuthUserId()
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState<number>(20)
  const [exporting, setExporting] = useState(false)
  const [search, setSearch] = useState('')
  const [q, setQ] = useState('')
  const [status, setStatus] = useState(ALL)
  const [severity, setSeverity] = useState(ALL)
  const [cls, setCls] = useState(ALL)

  useEffect(() => {
    const t = setTimeout(() => setQ(search.trim()), 300)
    return () => clearTimeout(t)
  }, [search])

  /** Server-side filters (also applied to the CSV export). */
  const filters = useMemo<InspectionListQuery>(
    () => ({
      ...(q && { q }),
      ...(status !== ALL && { status: status as InspectionStatus }),
      ...(severity !== ALL && { severity: severity as InspectionSeverity }),
      ...(cls !== ALL && { class_name: cls }),
    }),
    [q, status, severity, cls],
  )
  const filtered = Object.keys(filters).length > 0
  const query: InspectionListQuery = { ...filters, page, page_size: pageSize, sort: '-created_at' }

  const key = ready ? inspectionsKey(userId, query) : null
  const { data, error, isLoading, isValidating, mutate } = useSWR(
    key,
    () => inspectionsApi.list(query),
    { revalidateOnMount: true, revalidateOnFocus: false, keepPreviousData: false, shouldRetryOnError: false },
  )
  const onFilter = (setter: (v: string) => void) => (v: string) => {
    setter(v)
    setPage(1)
  }

  const items = data?.items ?? []
  const total = data?.total ?? 0
  const pageCount = Math.max(1, Math.ceil(total / pageSize))
  const signedOut = ready && !userId
  const unauthorized = error instanceof ApiError && error.status === 401

  async function exportCsv() {
    setExporting(true)
    try {
      const all: InspectionSummary[] = []
      for (let p = 1; p <= EXPORT_MAX_PAGES; p++) {
        const res = await inspectionsApi.list({ ...filters, page: p, page_size: EXPORT_PAGE_SIZE, sort: '-created_at' })
        all.push(...res.items)
        if (all.length >= res.total || res.items.length === 0) break
      }
      download(inspectionsToCsv(all, CLASS_IDS), 'smartmunicipality-road-inspections.csv')
    } catch (e) {
      toast.error(describeApiError(e))
    } finally {
      setExporting(false)
    }
  }

  return (
    <div className="flex flex-col gap-6">
      <div className="grid gap-4 sm:grid-cols-3">
        <Card>
          <CardHeader>
            <CardDescription>Saved inspections</CardDescription>
            <CardTitle className="font-mono text-2xl" data-testid="history-count">
              {data ? total : '–'}
            </CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader>
            <CardDescription>Segmented regions (this page)</CardDescription>
            <CardTitle className="font-mono text-2xl">
              {data ? items.reduce((sum, i) => sum + i.region_count, 0) : '–'}
            </CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader>
            <CardDescription>Storage</CardDescription>
            <CardTitle className="text-base">Server database, your account only</CardTitle>
          </CardHeader>
        </Card>
      </div>

      <Card>
        <CardHeader className="flex-row flex-wrap items-start justify-between gap-3">
          <div className="flex flex-col gap-1">
            <CardTitle>Inspection history</CardTitle>
            <CardDescription>
              One row per inspection saved by the API (POST /inspections). Only your own inspections are listed.
            </CardDescription>
          </div>
          <div className="flex gap-2">
            <Button variant="ghost" onClick={() => void mutate()} disabled={!key || isValidating}>
              <RefreshCw data-icon="inline-start" aria-hidden className={isValidating ? 'animate-spin' : undefined} />
              Refresh
            </Button>
            <Button variant="outline" onClick={() => void exportCsv()} disabled={!total || exporting}>
              <Download data-icon="inline-start" aria-hidden />
              {exporting ? 'Exporting…' : 'Export CSV'}
            </Button>
          </div>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center" aria-label="Filters">
            <Input
              className="sm:max-w-xs"
              placeholder="Search file name"
              aria-label="Search history by file name"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value)
                setPage(1)
              }}
            />
            <NativeSelect label="Status" value={status} onChange={onFilter(setStatus)} options={[{ value: ALL, label: 'All statuses' }, ...STATUS_OPTIONS]} />
            <NativeSelect label="Severity" value={severity} onChange={onFilter(setSeverity)} options={[{ value: ALL, label: 'All severities' }, ...SEVERITY_OPTIONS]} />
            <NativeSelect label="Class" value={cls} onChange={onFilter(setCls)} options={[{ value: ALL, label: 'All classes' }, ...CLASS_OPTIONS]} />
          </div>
          {signedOut ? (
            <Alert>
              <AlertCircle aria-hidden />
              <AlertTitle>Not signed in</AlertTitle>
              <AlertDescription>
                Sign in to see your saved inspections. <Link href="/login" className="underline">Go to sign in</Link>
              </AlertDescription>
            </Alert>
          ) : error ? (
            <Alert variant="destructive" data-testid="history-error">
              <AlertCircle aria-hidden />
              <AlertTitle>{unauthorized ? 'Session expired' : 'Could not load the history'}</AlertTitle>
              <AlertDescription className="flex flex-col items-start gap-2">
                <span>{describeApiError(error)}</span>
                {unauthorized ? (
                  <Link href="/login" className="underline">
                    Sign in again
                  </Link>
                ) : (
                  <Button size="sm" variant="outline" onClick={() => void mutate()}>
                    Retry
                  </Button>
                )}
              </AlertDescription>
            </Alert>
          ) : !ready || isLoading || !data ? (
            <div className="flex flex-col gap-2" role="status" aria-label="Loading history">
              {Array.from({ length: 4 }, (_, i) => (
                <Skeleton key={i} className="h-9 w-full" />
              ))}
            </div>
          ) : items.length === 0 && total === 0 && filtered ? (
            <p className="py-8 text-center text-sm text-muted-foreground" data-testid="history-no-match">
              No saved inspection matches these filters.
            </p>
          ) : items.length === 0 && total === 0 ? (
            <Empty className="border-0">
              <EmptyHeader>
                <EmptyMedia variant="icon">
                  <History aria-hidden />
                </EmptyMedia>
                <EmptyTitle>No saved inspection yet</EmptyTitle>
                <EmptyDescription>Analyses run from the Road Damage page are saved here.</EmptyDescription>
              </EmptyHeader>
              <EmptyContent>
                <Button render={<Link href="/dashboard/road-damage" />} nativeButton={false}>
                  Analyze a road image
                </Button>
              </EmptyContent>
            </Empty>
          ) : (
            <div className="overflow-x-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>#</TableHead>
                    <TableHead>Date</TableHead>
                    <TableHead>File</TableHead>
                    <TableHead className="text-right">Size</TableHead>
                    <TableHead className="text-right">Regions</TableHead>
                    {CLASS_IDS.map((c) => (
                      <TableHead key={c} className="text-right">
                        {labelForClass(c)}
                      </TableHead>
                    ))}
                    <TableHead>Status</TableHead>
                    <TableHead>Severity</TableHead>
                    <TableHead className="text-right">Inference</TableHead>
                    <TableHead>Model</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody className="font-mono text-xs tabular-nums">
                  {items.map((i) => (
                    <TableRow key={i.id} data-testid="history-row">
                      <TableCell>{i.id}</TableCell>
                      <TableCell className="font-sans">{formatTime(i.created_at)}</TableCell>
                      <TableCell className="max-w-48 truncate font-sans" title={i.original_filename ?? undefined}>
                        {i.original_filename ?? '–'}
                      </TableCell>
                      <TableCell className="text-right">
                        {i.image_width}×{i.image_height}
                      </TableCell>
                      <TableCell className="text-right">{i.region_count}</TableCell>
                      {CLASS_IDS.map((c) => (
                        <TableCell key={c} className="text-right">
                          {i.regions_by_class[c] ?? 0}
                        </TableCell>
                      ))}
                      <TableCell className="font-sans">{i.status.replace('_', ' ')}</TableCell>
                      <TableCell className="font-sans">{i.severity ?? '–'}</TableCell>
                      <TableCell className="text-right">{Math.round(i.inference_ms)} ms</TableCell>
                      <TableCell>{i.model_version}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          )}

          {data && total > 0 && (
            <nav className="flex flex-wrap items-center justify-between gap-3 text-sm" aria-label="Pagination">
              <label className="flex items-center gap-2 text-muted-foreground">
                Rows per page
                <select
                  className="rounded-md border border-border bg-background px-2 py-1 text-foreground"
                  value={pageSize}
                  onChange={(e) => {
                    setPageSize(Number(e.target.value))
                    setPage(1)
                  }}
                >
                  {PAGE_SIZES.map((n) => (
                    <option key={n} value={n}>
                      {n}
                    </option>
                  ))}
                </select>
              </label>
              <div className="flex items-center gap-2">
                <span className="text-muted-foreground" data-testid="page-info">
                  Page {page} of {pageCount} · {total} inspection{total === 1 ? '' : 's'}
                </span>
                <Button size="sm" variant="outline" disabled={page <= 1} onClick={() => setPage(page - 1)}>
                  <ChevronLeft aria-hidden />
                  <span className="sr-only">Previous page</span>
                </Button>
                <Button size="sm" variant="outline" disabled={page >= pageCount} onClick={() => setPage(page + 1)}>
                  <ChevronRight aria-hidden />
                  <span className="sr-only">Next page</span>
                </Button>
              </div>
            </nav>
          )}
        </CardContent>
      </Card>

      <LegacyBrowserHistory />
    </div>
  )
}

/**
 * Analyses recorded by an earlier version of this page in this browser only (localStorage). They
 * are not on the server, not shown in the list above, and never sent anywhere. Kept until the user
 * explicitly removes this browser copy; this never calls the API.
 */
function LegacyBrowserHistory() {
  const entries = useHistory()
  if (entries.length === 0) return null

  function clearLocal() {
    if (!window.confirm('Remove the older browser-only records from this browser? Saved inspections are not affected.')) return
    clearHistory()
    toast.success('Browser-only records removed from this browser')
  }

  return (
    <Card data-testid="legacy-history">
      <CardHeader>
        <CardTitle className="text-base">Older browser-only records</CardTitle>
        <CardDescription>
          {entries.length} analys{entries.length === 1 ? 'is' : 'es'} recorded in this browser before inspections
          were saved on the server. They exist only here (not on other devices) and are not part of the list above.
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-wrap gap-2">
        <Button
          variant="outline"
          size="sm"
          onClick={() => download(historyToCsv(entries, CLASS_IDS), 'smartmunicipality-browser-only-analyses.csv')}
        >
          <Download data-icon="inline-start" aria-hidden />
          Export browser-only CSV
        </Button>
        <Button variant="ghost" size="sm" onClick={clearLocal}>
          <Trash2 data-icon="inline-start" aria-hidden />
          Remove browser copy
        </Button>
      </CardContent>
    </Card>
  )
}
