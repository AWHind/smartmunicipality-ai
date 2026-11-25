'use client'

import { useEffect, useMemo, useState } from 'react'
import { usePathname, useRouter, useSearchParams } from 'next/navigation'
import { ChevronLeft, ChevronRight, Search, SearchX } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardFooter, CardHeader } from '@/components/ui/card'
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from '@/components/ui/empty'
import { InputGroup, InputGroupAddon, InputGroupInput } from '@/components/ui/input-group'
import { InspectionsTable } from '@/components/anomalies/anomalies-table'
import { InspectionDrawer } from '@/components/anomalies/anomaly-drawer'
import { ALL, CLASS_OPTIONS, NativeSelect, SEVERITY_OPTIONS, STATUS_OPTIONS } from '@/components/shared/native-select'
import { QueryState } from '@/components/shared/query-state'
import { useInspectionList } from '@/hooks/use-inspections'
import type { InspectionListQuery, InspectionSeverity, InspectionStatus } from '@/lib/api/types'

const PAGE_SIZE = 20
const SORTS = [
  { value: '-created_at', label: 'Newest first' },
  { value: 'created_at', label: 'Oldest first' },
  { value: '-region_count', label: 'Most regions' },
  { value: 'region_count', label: 'Fewest regions' },
]

/** Review & interventions: the user's persisted inspections, server-side filters and pagination. */
export function AnomaliesManager() {
  const router = useRouter()
  const pathname = usePathname()
  const params = useSearchParams()
  const openId = Number(params.get('inspection')) || null

  const [search, setSearch] = useState('')
  const [q, setQ] = useState('')
  const [status, setStatus] = useState(ALL)
  const [severity, setSeverity] = useState(ALL)
  const [cls, setCls] = useState(ALL)
  const [gps, setGps] = useState(ALL)
  const [sort, setSort] = useState('-created_at')
  const [page, setPage] = useState(1)

  useEffect(() => {
    const t = setTimeout(() => setQ(search.trim()), 300)
    return () => clearTimeout(t)
  }, [search])

  const query = useMemo<InspectionListQuery>(
    () => ({
      page,
      page_size: PAGE_SIZE,
      sort: sort as InspectionListQuery['sort'],
      ...(q && { q }),
      ...(status !== ALL && { status: status as InspectionStatus }),
      ...(severity !== ALL && { severity: severity as InspectionSeverity }),
      ...(cls !== ALL && { class_name: cls }),
      ...(gps !== ALL && { has_location: gps === 'yes' }),
    }),
    [page, sort, q, status, severity, cls, gps],
  )
  const list = useInspectionList(query)
  const total = list.data?.total ?? 0
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE))
  const filtered = Boolean(q || status !== ALL || severity !== ALL || cls !== ALL || gps !== ALL)

  const change = (setter: (v: string) => void) => (v: string) => {
    setter(v)
    setPage(1)
  }
  const reset = () => {
    setSearch('')
    setQ('')
    setStatus(ALL)
    setSeverity(ALL)
    setCls(ALL)
    setGps(ALL)
    setPage(1)
  }
  const select = (id: number | null) => {
    const next = new URLSearchParams(params.toString())
    if (id === null) next.delete('inspection')
    else next.set('inspection', String(id))
    router.replace(`${pathname}${next.size ? `?${next}` : ''}`, { scroll: false })
  }

  return (
    <>
      <Card className="gap-0 py-0">
        <CardHeader className="flex flex-col gap-3 border-b border-border py-4 xl:flex-row xl:items-center xl:justify-between">
          <InputGroup className="w-full xl:max-w-xs">
            <InputGroupAddon>
              <Search />
            </InputGroupAddon>
            <InputGroupInput
              placeholder="Search file name"
              aria-label="Search inspections by file name"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value)
                setPage(1)
              }}
            />
          </InputGroup>
          <div className="grid grid-cols-2 gap-2 sm:flex sm:flex-wrap sm:items-center">
            <NativeSelect label="Status" value={status} onChange={change(setStatus)} options={[{ value: ALL, label: 'All statuses' }, ...STATUS_OPTIONS]} />
            <NativeSelect label="Severity" value={severity} onChange={change(setSeverity)} options={[{ value: ALL, label: 'All severities' }, ...SEVERITY_OPTIONS]} />
            <NativeSelect label="Class" value={cls} onChange={change(setCls)} options={[{ value: ALL, label: 'All classes' }, ...CLASS_OPTIONS]} />
            <NativeSelect
              label="GPS"
              value={gps}
              onChange={change(setGps)}
              options={[
                { value: ALL, label: 'With or without GPS' },
                { value: 'yes', label: 'With GPS' },
                { value: 'no', label: 'Without GPS' },
              ]}
            />
            <NativeSelect label="Sort by" value={sort} onChange={change(setSort)} options={SORTS} />
          </div>
        </CardHeader>

        <CardContent className="px-0">
          <div className="px-4 py-4">
            <QueryState ready={list.ready} userId={list.userId} error={list.error} isLoading={list.isLoading || !list.data} onRetry={() => void list.mutate()} label="inspections" rows={5}>
              {list.data && list.data.items.length > 0 ? (
                <div className="-mx-4">
                  <InspectionsTable rows={list.data.items} onSelect={(r) => select(r.id)} selectedId={openId ?? undefined} />
                </div>
              ) : (
                <Empty className="py-12" data-testid="review-empty">
                  <EmptyHeader>
                    <EmptyMedia variant="icon">
                      <SearchX />
                    </EmptyMedia>
                    <EmptyTitle>{filtered ? 'No inspection matches these filters' : 'No saved inspection yet'}</EmptyTitle>
                    <EmptyDescription>
                      {filtered ? 'Clear the search or widen the filters.' : 'Inspections appear here after an analysis on the Road Damage page.'}
                    </EmptyDescription>
                  </EmptyHeader>
                  {filtered && (
                    <Button variant="outline" onClick={reset}>
                      Reset filters
                    </Button>
                  )}
                </Empty>
              )}
            </QueryState>
          </div>
        </CardContent>

        <CardFooter className="flex items-center justify-between gap-4 border-t border-border py-3">
          <p className="text-sm text-muted-foreground" aria-live="polite" data-testid="review-range">
            {total === 0 ? '0 results' : `${(page - 1) * PAGE_SIZE + 1}–${Math.min(page * PAGE_SIZE, total)} of ${total}`}
          </p>
          <nav aria-label="Pagination" className="flex items-center gap-2">
            <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>
              <ChevronLeft data-icon="inline-start" />
              Previous
            </Button>
            <span className="font-mono text-xs tabular-nums text-muted-foreground">
              {page}/{pageCount}
            </span>
            <Button variant="outline" size="sm" disabled={page >= pageCount} onClick={() => setPage(page + 1)}>
              Next
              <ChevronRight data-icon="inline-end" />
            </Button>
          </nav>
        </CardFooter>
      </Card>

      <InspectionDrawer id={openId} onClose={() => select(null)} />
    </>
  )
}
