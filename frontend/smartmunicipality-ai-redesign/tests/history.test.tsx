import { act, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { SWRConfig } from 'swr'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const auth = vi.hoisted(() => ({
  userId: 'user-A' as string | null,
  listeners: [] as ((id: string | null) => void)[],
}))

vi.mock('@/lib/api/auth-token', () => ({
  getAccessToken: vi.fn(async () => (auth.userId ? `token-for-${auth.userId}` : null)),
  refreshAccessToken: vi.fn(async () => null),
  getCurrentUserId: vi.fn(async () => auth.userId),
  onAuthUserChange: vi.fn((listener: (id: string | null) => void) => {
    auth.listeners.push(listener)
    return () => {}
  }),
}))

import { AnalysisHistory } from '@/app/dashboard/history/report-export'
import { normalizePrediction } from '@/lib/api/client'
import type { InspectionSummary } from '@/lib/api/types'
import { HISTORY_KEY, addHistoryEntry, summarize } from '@/lib/history'
import { PREDICTION, jsonResponse, summaryOf } from './fixtures'

const fetchMock = vi.fn<typeof fetch>()
let listRoute: (url: URL, headers: Headers) => Response | Promise<Response>

function pageOf(items: InspectionSummary[], total = items.length, page = 1, page_size = 20) {
  return jsonResponse({ items, total, page, page_size })
}

function renderHistory() {
  return render(
    <SWRConfig value={{ provider: () => new Map(), dedupingInterval: 0 }}>
      <AnalysisHistory />
    </SWRConfig>,
  )
}

const listCalls = () => fetchMock.mock.calls.filter(([u]) => String(u).includes('/inspections?'))
const lastQuery = () => new URL(String(listCalls().at(-1)?.[0])).searchParams

beforeEach(() => {
  vi.stubEnv('NEXT_PUBLIC_API_BASE_URL', 'http://localhost:8000')
  vi.stubGlobal('fetch', fetchMock)
  fetchMock.mockReset()
  auth.userId = 'user-A'
  auth.listeners = []
  listRoute = () => pageOf([summaryOf(2), summaryOf(1)])
  fetchMock.mockImplementation(async (input, init) => {
    const url = new URL(String(input))
    if (url.pathname === '/inspections' && (init?.method ?? 'GET') === 'GET') {
      return listRoute(url, new Headers(init?.headers))
    }
    throw new Error(`unexpected request ${init?.method ?? 'GET'} ${url}`)
  })
})

describe('persisted inspection history', () => {
  it('loads from GET /inspections with the user token and shows real summary fields', async () => {
    renderHistory()
    const rows = await screen.findAllByTestId('history-row')
    expect(rows).toHaveLength(2)
    expect(within(rows[0]).getByText('img-2.jpg')).toBeInTheDocument()
    expect(within(rows[0]).getByText('1300×1300')).toBeInTheDocument()
    expect(within(rows[0]).getByText('302 ms')).toBeInTheDocument()
    expect(screen.getByTestId('history-count')).toHaveTextContent('2')
    const [url, init] = listCalls()[0]
    expect(new URL(String(url)).searchParams.get('page')).toBe('1')
    expect(new URL(String(url)).searchParams.get('page_size')).toBe('20')
    expect(new Headers(init?.headers).get('Authorization')).toBe('Bearer token-for-user-A')
  })

  it('does not show columns the summary endpoint does not return', async () => {
    renderHistory()
    await screen.findAllByTestId('history-row')
    expect(screen.queryByText(/round trip/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/pixels\)/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/mean confidence/i)).not.toBeInTheDocument()
  })

  it('shows a loading state, then the data', async () => {
    let release!: () => void
    listRoute = () => new Promise((resolve) => (release = () => resolve(pageOf([summaryOf(1)]))))
    renderHistory()
    expect(await screen.findByRole('status', { name: /loading history/i })).toBeInTheDocument()
    release()
    expect(await screen.findAllByTestId('history-row')).toHaveLength(1)
  })

  it('shows an empty state', async () => {
    listRoute = () => pageOf([])
    renderHistory()
    expect(await screen.findByText('No saved inspection yet')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /export csv/i })).toBeDisabled()
  })

  it('shows an error with retry (503), then recovers', async () => {
    listRoute = () => jsonResponse({ code: 'PERSISTENCE_UNAVAILABLE', message: 'x' }, 503)
    renderHistory()
    const alert = await screen.findByTestId('history-error')
    expect(alert).toHaveTextContent(/database is unavailable/i)
    listRoute = () => pageOf([summaryOf(5)])
    await userEvent.setup().click(within(alert).getByRole('button', { name: 'Retry' }))
    expect(await screen.findAllByTestId('history-row')).toHaveLength(1)
  })

  it('handles an expired session (401) with a sign-in link, not a retry loop', async () => {
    listRoute = () => jsonResponse({ code: 'UNAUTHORIZED', message: 'Jeton expiré.', detail: { reason: 'expired' } }, 401)
    renderHistory()
    const alert = await screen.findByTestId('history-error')
    expect(alert).toHaveTextContent('Session expired')
    expect(within(alert).getByRole('link', { name: /sign in again/i })).toHaveAttribute('href', '/login')
    expect(within(alert).queryByRole('button', { name: 'Retry' })).not.toBeInTheDocument()
  })

  it('paginates with the backend page and page_size', async () => {
    listRoute = (url) => {
      const page = Number(url.searchParams.get('page'))
      const size = Number(url.searchParams.get('page_size'))
      const ids = Array.from({ length: 45 }, (_, i) => 45 - i).slice((page - 1) * size, page * size)
      return pageOf(ids.map((id) => summaryOf(id)), 45, page, size)
    }
    renderHistory()
    await screen.findAllByTestId('history-row')
    expect(screen.getByTestId('page-info')).toHaveTextContent('Page 1 of 3 · 45 inspections')
    const user = userEvent.setup()
    expect(screen.getByRole('button', { name: /previous page/i })).toBeDisabled()

    await user.click(screen.getByRole('button', { name: /next page/i }))
    await screen.findByText('img-25.jpg')
    expect(lastQuery().get('page')).toBe('2')
    expect(screen.queryByText('img-45.jpg')).not.toBeInTheDocument()

    await user.selectOptions(screen.getByRole('combobox', { name: /rows per page/i }), '50')
    await screen.findByText('img-1.jpg')
    expect(lastQuery().get('page')).toBe('1')
    expect(lastQuery().get('page_size')).toBe('50')
    expect(screen.getByTestId('page-info')).toHaveTextContent('Page 1 of 1')
  })

  it('exports CSV from persisted summaries (all pages, real fields only)', async () => {
    listRoute = (url) => {
      const page = Number(url.searchParams.get('page'))
      const size = Number(url.searchParams.get('page_size'))
      if (size === 100) {
        return page === 1
          ? pageOf([summaryOf(2, { severity: 'high', status: 'confirmed', original_filename: 'a "b".jpg' }), summaryOf(1)], 2, 1, 100)
          : pageOf([], 2, page, 100)
      }
      return pageOf([summaryOf(2), summaryOf(1)])
    }
    const blobs: Blob[] = []
    vi.mocked(URL.createObjectURL).mockImplementation((b) => {
      blobs.push(b as Blob)
      return 'blob:csv'
    })
    renderHistory()
    await screen.findAllByTestId('history-row')
    await userEvent.setup().click(screen.getByRole('button', { name: /export csv/i }))
    await vi.waitFor(() => expect(blobs).toHaveLength(1))

    const exportCall = listCalls().at(-1)!
    expect(new URL(String(exportCall[0])).searchParams.get('page_size')).toBe('100')
    const text = await new Promise<string>((resolve) => {
      const reader = new FileReader()
      reader.onload = () => resolve(String(reader.result))
      reader.readAsText(blobs[0])
    })
    const [header, row1, row2] = text.split('\r\n')
    expect(header).toBe(
      '"id","created_at","original_filename","image_width","image_height","region_count","regions_crack","regions_pothole","status","severity","model_version","inference_ms"',
    )
    expect(row1).toBe(
      '"2","2026-11-25T14:00:00Z","a ""b"".jpg","1300","1300","3","2","1","confirmed","high","R1-fp32-125c50ee","302.0"',
    )
    expect(row2).toContain('"1","2026-11-25T14:00:00Z","img-1.jpg"')
  })

  it('never shows the previous user cached list after a user switch or sign-out', async () => {
    listRoute = (_url, headers) => {
      const token = headers.get('Authorization')
      if (token === 'Bearer token-for-user-A') return pageOf([summaryOf(1, { original_filename: 'a-private.jpg' })])
      if (token === 'Bearer token-for-user-B') {
        return new Promise((resolve) => setTimeout(() => resolve(pageOf([summaryOf(9, { original_filename: 'b-own.jpg' })])), 30))
      }
      return jsonResponse({ code: 'UNAUTHORIZED', message: 'x' }, 401)
    }
    renderHistory()
    await screen.findByText('a-private.jpg')

    auth.userId = 'user-B'
    act(() => auth.listeners.forEach((l) => l('user-B')))
    expect(screen.queryByText('a-private.jpg')).not.toBeInTheDocument() // not even while B loads
    expect(await screen.findByText('b-own.jpg')).toBeInTheDocument()
    expect(screen.queryByText('a-private.jpg')).not.toBeInTheDocument()

    auth.userId = null
    act(() => auth.listeners.forEach((l) => l(null)))
    expect(await screen.findByText('Not signed in')).toBeInTheDocument()
    expect(screen.queryByText('b-own.jpg')).not.toBeInTheDocument()
    expect(screen.queryAllByTestId('history-row')).toHaveLength(0)
  })

  it('keeps old browser-only records separate, never mixed with server rows', async () => {
    addHistoryEntry(summarize(normalizePrediction(PREDICTION, 500), { name: 'old-local.png', size: 10 }))
    renderHistory()
    await screen.findAllByTestId('history-row')
    expect(screen.queryByText('old-local.png')).not.toBeInTheDocument()
    const legacy = screen.getByTestId('legacy-history')
    expect(legacy).toHaveTextContent(/1 analysis recorded in this browser/i)
    expect(screen.getByTestId('history-count')).toHaveTextContent('2')
  })

  it('makes no DELETE request: the only clear action removes the browser copy', async () => {
    addHistoryEntry(summarize(normalizePrediction(PREDICTION, 500), { name: 'old-local.png', size: 10 }))
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    renderHistory()
    await screen.findAllByTestId('history-row')
    const before = fetchMock.mock.calls.length
    await userEvent.setup().click(screen.getByRole('button', { name: /remove browser copy/i }))
    expect(fetchMock.mock.calls.length).toBe(before)
    expect(fetchMock.mock.calls.every(([, init]) => (init?.method ?? 'GET') !== 'DELETE')).toBe(true)
    expect(JSON.parse(window.localStorage.getItem(HISTORY_KEY) ?? 'null')).toEqual([])
    expect(screen.queryByTestId('legacy-history')).not.toBeInTheDocument()
    expect(screen.getAllByTestId('history-row')).toHaveLength(2) // server rows untouched
  })

  it('does not delete existing browser-only data automatically', async () => {
    addHistoryEntry(summarize(normalizePrediction(PREDICTION, 500), { name: 'old-local.png', size: 10 }))
    renderHistory()
    await screen.findAllByTestId('history-row')
    expect(JSON.parse(window.localStorage.getItem(HISTORY_KEY) ?? '[]')).toHaveLength(1)
  })
})
