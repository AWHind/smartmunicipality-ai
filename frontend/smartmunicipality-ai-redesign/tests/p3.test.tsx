import { act, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { SWRConfig } from 'swr'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const auth = vi.hoisted(() => ({ userId: 'user-A' as string | null }))
const nav = vi.hoisted(() => ({ params: new URLSearchParams(), replace: vi.fn() }))

vi.mock('@/lib/api/auth-token', () => ({
  getAccessToken: vi.fn(async () => (auth.userId ? `token-${auth.userId}` : null)),
  refreshAccessToken: vi.fn(async () => null),
  getCurrentUserId: vi.fn(async () => auth.userId),
  onAuthUserChange: vi.fn(() => () => {}),
}))
vi.mock('next/navigation', () => ({
  useRouter: () => ({ replace: nav.replace, push: vi.fn(), refresh: vi.fn() }),
  usePathname: () => '/dashboard/anomalies',
  useSearchParams: () => nav.params,
}))
vi.mock('@/components/map/map-view', () => ({
  MapView: ({ points, onSelect }: { points: { inspection_id: number }[]; onSelect?: (p: unknown) => void }) => (
    <div data-testid="map">
      {points.map((p) => (
        <button key={p.inspection_id} type="button" onClick={() => onSelect?.(p)}>
          marker-{p.inspection_id}
        </button>
      ))}
    </div>
  ),
  MapLegend: () => <div>legend</div>,
}))

import { DashboardOverview } from '@/components/dashboard/overview'
import { AnalyticsView } from '@/components/dashboard/analytics-view'
import { CityMap } from '@/components/map/city-map'
import { AnomaliesManager } from '@/components/anomalies/anomalies-manager'
import { DetectionWorkspace } from '@/components/detection/detection-workspace'
import { PlatformShowcase } from '@/components/landing/platform-showcase'
import type { InspectionLocations, InspectionStats, InspectionTrends } from '@/lib/api/types'
import { HEALTH_OK, INSPECTION_CREATED, METADATA, jsonResponse, pngFile, summaryOf } from './fixtures'

const STATS: InspectionStats = {
  total_inspections: 7,
  distinct_images: 6,
  inspections_with_regions: 5,
  regions_total: 23,
  regions_by_class: { crack: 15, pothole: 8 },
  inspections_by_class: { crack: 5, pothole: 3 },
  status_counts: { new: 4, in_review: 1, confirmed: 1, false_positive: 0, assigned: 0, resolved: 1 },
  severity_counts: { low: 0, medium: 1, high: 2, critical: 1, unset: 3 },
  inference_ms: { count: 7, mean: 420.4, median: 401.2, p95: 610.9, min: 300, max: 650 },
  first_inspection_at: '2026-11-20T10:00:00Z',
  last_inspection_at: '2026-11-25T10:00:00Z',
  location_storage: true,
  located_inspections: 2,
}

function trendsOf(bucket: 'day' | 'week' | 'month', n: number): InspectionTrends {
  return {
    bucket,
    timezone: 'UTC',
    points: Array.from({ length: n }, (_, i) => ({
      start: new Date(Date.UTC(2026, 10, 25 - (n - 1 - i))).toISOString(),
      end: new Date(Date.UTC(2026, 10, 26 - (n - 1 - i))).toISOString(),
      inspections: i === n - 1 ? 3 : 0,
      regions: i === n - 1 ? 9 : 0,
      regions_by_class: { crack: i === n - 1 ? 6 : 0, pothole: i === n - 1 ? 3 : 0 },
    })),
  }
}

const LOCATIONS: InspectionLocations = {
  location_storage: true,
  reason: null,
  total_inspections: 7,
  located_inspections: 2,
  points: [
    { inspection_id: 3, latitude: 48.85833, longitude: 2.29444, source: 'exif', status: 'confirmed', severity: 'high', region_count: 4, regions_by_class: { crack: 3, pothole: 1 }, original_filename: 'paris.jpg', created_at: '2026-11-25T10:00:00Z' },
    { inspection_id: 5, latitude: -22.9, longitude: -43.2, source: 'exif', status: 'new', severity: null, region_count: 1, regions_by_class: { pothole: 1 }, original_filename: 'rio.jpg', created_at: '2026-11-24T10:00:00Z' },
  ],
}

type Handler = (url: URL, init?: RequestInit) => Response | Promise<Response>
const fetchMock = vi.fn<typeof fetch>()
let routes: Record<string, Handler>

function setRoutes(overrides: Record<string, Handler> = {}) {
  routes = {
    'GET /inspections/stats': () => jsonResponse(STATS),
    'GET /inspections/trends': (u) => jsonResponse(trendsOf(u.searchParams.get('bucket') as 'day', Number(u.searchParams.get('periods')))),
    'GET /inspections/locations': () => jsonResponse(LOCATIONS),
    'GET /inspections': (u) => {
      const size = Number(u.searchParams.get('page_size') ?? 20)
      return jsonResponse({ items: [summaryOf(3, { has_location: true }), summaryOf(2)].slice(0, size), total: 42, page: Number(u.searchParams.get('page') ?? 1), page_size: size })
    },
    'GET /inspections/3': () => jsonResponse({ ...INSPECTION_CREATED, id: 3, original_filename: 'paris.jpg', history: [] }),
    'GET /inspections/3/image': () => new Response(new Uint8Array([1, 2, 3]), { headers: { 'Content-Type': 'image/jpeg' } }),
    'PATCH /inspections/3': (_u, init) => jsonResponse({ ...INSPECTION_CREATED, id: 3, ...JSON.parse(String(init?.body)) }),
    'GET /health': () => jsonResponse(HEALTH_OK),
    'GET /model/metadata': () => jsonResponse(METADATA),
    'POST /inspections': () => jsonResponse(INSPECTION_CREATED, 201),
    ...overrides,
  }
}

beforeEach(() => {
  vi.stubEnv('NEXT_PUBLIC_API_BASE_URL', 'http://localhost:8000')
  vi.stubGlobal('fetch', fetchMock)
  fetchMock.mockReset()
  auth.userId = 'user-A'
  nav.params = new URLSearchParams()
  nav.replace.mockReset()
  setRoutes()
  fetchMock.mockImplementation(async (input, init) => {
    const url = new URL(String(input))
    const key = `${init?.method ?? 'GET'} ${url.pathname}`
    const handler = routes[key]
    if (!handler) throw new Error(`unexpected ${key}`)
    return handler(url, init)
  })
})

const calls = (method: string, path: string) =>
  fetchMock.mock.calls.filter(([u, i]) => (i?.method ?? 'GET') === method && new URL(String(u)).pathname === path)

function wrap(node: React.ReactNode) {
  return render(<SWRConfig value={{ provider: () => new Map(), dedupingInterval: 0 }}>{node}</SWRConfig>)
}

const NO_DEMO = [/demo data/i, /12,486/, /waste anomalies/i, /across both models/i, /longitudinal/i, /Demo Zone/i]

describe('dashboard', () => {
  it('shows indicators computed by the API, with the user token, and no demo values', async () => {
    const { container } = wrap(<DashboardOverview />)
    const kpis = await screen.findByTestId('kpis')
    expect(kpis).toHaveTextContent('Inspections7')
    expect(kpis).toHaveTextContent('6 distinct images')
    expect(kpis).toHaveTextContent('Segmented regions23')
    expect(kpis).toHaveTextContent('15 crack · 8 pothole')
    expect(kpis).toHaveTextContent('Awaiting review4')
    expect(kpis).toHaveTextContent('401 ms')
    expect(kpis).toHaveTextContent('High / critical (manual)3')
    expect(kpis).toHaveTextContent('Geolocated2')
    expect(await screen.findByTestId('trends-chart')).toBeInTheDocument()
    expect(await screen.findByTestId('map')).toBeInTheDocument()
    expect(await screen.findAllByTestId('inspection-row')).toHaveLength(2)
    expect(new Headers(calls('GET', '/inspections/stats')[0][1]?.headers).get('Authorization')).toBe('Bearer token-user-A')
    const trends = new URL(String(calls('GET', '/inspections/trends')[0][0]))
    expect([trends.searchParams.get('bucket'), trends.searchParams.get('periods')]).toEqual(['day', '14'])
    for (const re of NO_DEMO) expect(container.textContent).not.toMatch(re)
  })

  it('shows an empty state when the user has no inspection', async () => {
    setRoutes({ 'GET /inspections/stats': () => jsonResponse({ ...STATS, total_inspections: 0, distinct_images: 0, regions_total: 0, inference_ms: null }) })
    wrap(<DashboardOverview />)
    expect(await screen.findByTestId('dashboard-empty')).toHaveTextContent('No inspection yet')
  })

  it('explains a missing GPS storage instead of drawing points', async () => {
    setRoutes({
      'GET /inspections/stats': () => jsonResponse({ ...STATS, location_storage: false, located_inspections: null }),
      'GET /inspections/locations': () => jsonResponse({ ...LOCATIONS, location_storage: false, points: [], located_inspections: 0, reason: 'migrate' }),
    })
    wrap(<DashboardOverview />)
    expect(await screen.findByTestId('map-preview-empty')).toHaveTextContent(/migration 3/)
    expect(screen.queryByTestId('map')).not.toBeInTheDocument()
  })

  it('shows an error with retry, then recovers', async () => {
    let fail = true
    setRoutes({ 'GET /inspections/stats': () => (fail ? jsonResponse({ code: 'PERSISTENCE_UNAVAILABLE', message: 'x' }, 503) : jsonResponse(STATS)) })
    wrap(<DashboardOverview />)
    const alert = await screen.findByTestId('query-error')
    expect(alert).toHaveTextContent(/database is unavailable/i)
    fail = false
    await userEvent.setup().click(within(alert).getByRole('button', { name: /retry/i }))
    expect(await screen.findByTestId('kpis')).toBeInTheDocument()
  })

  it('handles an expired session with a sign-in link', async () => {
    setRoutes({ 'GET /inspections/stats': () => jsonResponse({ code: 'UNAUTHORIZED', message: 'x' }, 401) })
    wrap(<DashboardOverview />)
    const alert = await screen.findByTestId('query-error')
    expect(alert).toHaveTextContent('Session expired')
    expect(within(alert).getByRole('link', { name: /sign in again/i })).toHaveAttribute('href', '/login')
  })

  it('asks to sign in when there is no session (no request sent)', async () => {
    auth.userId = null
    wrap(<DashboardOverview />)
    expect(await screen.findByTestId('signed-out')).toBeInTheDocument()
    expect(calls('GET', '/inspections/stats')).toHaveLength(0)
  })
})

describe('analytics', () => {
  it('renders real trends and switches period granularity', async () => {
    wrap(<AnalyticsView />)
    expect(await screen.findByTestId('trends-chart')).toBeInTheDocument()
    expect(screen.getAllByTestId('trend-row')).toHaveLength(1) // only the period with inspections
    expect(screen.getByTestId('latency')).toHaveTextContent('Median401 ms')
    expect(screen.getByTestId('severity-chart')).toBeInTheDocument()
    await userEvent.setup().click(screen.getByRole('tab', { name: 'Weekly' }))
    await vi.waitFor(() => {
      const last = new URL(String(calls('GET', '/inspections/trends').at(-1)?.[0]))
      expect([last.searchParams.get('bucket'), last.searchParams.get('periods')]).toEqual(['week', '12'])
    })
  })

  it('shows an empty state without inventing a history', async () => {
    setRoutes({ 'GET /inspections/stats': () => jsonResponse({ ...STATS, total_inspections: 0, inference_ms: null }) })
    wrap(<AnalyticsView />)
    expect(await screen.findByTestId('analytics-empty')).toBeInTheDocument()
    expect(screen.queryByTestId('trends-chart')).not.toBeInTheDocument()
  })
})

describe('map', () => {
  it('draws only real GPS points and links a selection to the review page', async () => {
    wrap(<CityMap />)
    expect(await screen.findByTestId('map-coverage')).toHaveTextContent('2 of 7 inspections have a GPS position')
    await userEvent.setup().click(screen.getByRole('button', { name: 'marker-3' }))
    const panel = screen.getByTestId('map-selection')
    expect(panel).toHaveTextContent('48.85833, 2.29444')
    expect(panel).toHaveTextContent('Photo EXIF')
    expect(within(panel).getByText(/open in review/i).closest('a')).toHaveAttribute('href', '/dashboard/anomalies?inspection=3')
  })

  it('says that no geolocation is available instead of placing anything', async () => {
    setRoutes({ 'GET /inspections/locations': () => jsonResponse({ ...LOCATIONS, points: [], located_inspections: 0 }) })
    wrap(<CityMap />)
    expect(await screen.findByTestId('map-empty')).toHaveTextContent('No geolocation data available')
    expect(screen.queryByTestId('map')).not.toBeInTheDocument()
  })

  it('explains when GPS storage is not enabled (schema version 2)', async () => {
    setRoutes({ 'GET /inspections/locations': () => jsonResponse({ ...LOCATIONS, location_storage: false, reason: 'Run the migration.', points: [], located_inspections: 0 }) })
    wrap(<CityMap />)
    expect(await screen.findByTestId('map-storage-disabled')).toHaveTextContent('Run the migration.')
  })
})

describe('review & interventions', () => {
  it('lists inspections with server-side filters and pagination', async () => {
    wrap(<AnomaliesManager />)
    expect(await screen.findAllByTestId('inspection-row')).toHaveLength(2)
    expect(screen.getByTestId('review-range')).toHaveTextContent('1–20 of 42')
    const user = userEvent.setup()
    await user.selectOptions(screen.getByRole('combobox', { name: 'Status' }), 'confirmed')
    await user.selectOptions(screen.getByRole('combobox', { name: 'GPS' }), 'yes')
    await user.selectOptions(screen.getByRole('combobox', { name: 'Class' }), 'pothole')
    await vi.waitFor(() => {
      const q = new URL(String(calls('GET', '/inspections').at(-1)?.[0])).searchParams
      expect([q.get('status'), q.get('has_location'), q.get('class_name'), q.get('page')]).toEqual(['confirmed', 'true', 'pothole', '1'])
    })
    await user.click(screen.getByRole('button', { name: /next/i }))
    await vi.waitFor(() => expect(new URL(String(calls('GET', '/inspections').at(-1)?.[0])).searchParams.get('page')).toBe('2'))
  })

  it('opens an inspection from the URL and saves a manual review with PATCH', async () => {
    nav.params = new URLSearchParams('inspection=3')
    wrap(<AnomaliesManager />)
    const drawer = await screen.findByTestId('inspection-drawer')
    await within(drawer).findByRole('combobox', { name: 'Status' })
    const save = within(drawer).getByRole('button', { name: /save changes/i })
    expect(save).toBeDisabled() // nothing changed, nothing to save
    const user = userEvent.setup()
    await user.selectOptions(within(drawer).getByRole('combobox', { name: 'Status' }), 'confirmed')
    await user.selectOptions(within(drawer).getByRole('combobox', { name: 'Severity (manual)' }), 'high')
    await user.type(within(drawer).getByRole('textbox', { name: 'History comment' }), 'checked on site')
    await user.click(save)
    await vi.waitFor(() => expect(calls('PATCH', '/inspections/3')).toHaveLength(1))
    const [, init] = calls('PATCH', '/inspections/3')[0]
    expect(JSON.parse(String(init?.body))).toEqual({ status: 'confirmed', severity: 'high', comment: 'checked on site' })
    expect(new Headers(init?.headers).get('Authorization')).toBe('Bearer token-user-A')
    expect(calls('GET', '/inspections/3/image')).toHaveLength(1)
    // before migration 4 the assignment panel explains why teams are unavailable (no fake team)
    expect(within(drawer).getByRole('region', { name: 'Team assignment' })).toBeInTheDocument()
  })

  it('shows the API error when saving fails, without claiming success', async () => {
    nav.params = new URLSearchParams('inspection=3')
    setRoutes({ 'PATCH /inspections/3': () => jsonResponse({ code: 'INSPECTION_NOT_FOUND', message: 'x' }, 404) })
    wrap(<AnomaliesManager />)
    const drawer = await screen.findByTestId('inspection-drawer')
    const user = userEvent.setup()
    await user.selectOptions(await within(drawer).findByRole('combobox', { name: 'Status' }), 'resolved')
    await user.click(within(drawer).getByRole('button', { name: /save changes/i }))
    expect(await within(drawer).findByRole('alert')).toHaveTextContent(/does not exist or is not yours/i)
  })

  it('shows an empty state with a reset when filters match nothing', async () => {
    setRoutes({ 'GET /inspections': () => jsonResponse({ items: [], total: 0, page: 1, page_size: 20 }) })
    wrap(<AnomaliesManager />)
    expect(await screen.findByTestId('review-empty')).toHaveTextContent('No saved inspection yet')
    await userEvent.setup().selectOptions(screen.getByRole('combobox', { name: 'Severity' }), 'critical')
    expect(await screen.findByText('No inspection matches these filters')).toBeInTheDocument()
  })
})

describe('road damage GPS opt-in', () => {
  it('sends store_gps only when ticked and reports what happened', async () => {
    setRoutes({
      'POST /inspections': () =>
        jsonResponse({ ...INSPECTION_CREATED, gps_status: 'stored', has_location: true, location: { latitude: 48.85833, longitude: 2.29444, source: 'exif', recorded_at: '2026-11-25T10:00:00Z' } }, 201),
      'GET /inspections': () => jsonResponse({ items: [], total: 0, page: 1, page_size: 20 }),
    })
    wrap(<DetectionWorkspace samples={[]} />)
    const user = userEvent.setup()
    await user.upload(screen.getByTestId('file-input'), pngFile())
    await screen.findByText(/ready to analyze/i)
    const box = screen.getByRole('checkbox', { name: /save photo gps location/i })
    expect(box).not.toBeChecked() // opt-in, off by default
    await user.click(box)
    await user.click(screen.getByRole('button', { name: /analyze image/i }))
    expect(await screen.findByTestId('gps-status')).toHaveTextContent('GPS position saved from the photo EXIF data (48.85833, 2.29444)')
    expect((calls('POST', '/inspections')[0][1]?.body as FormData).get('store_gps')).toBe('true')
  })

  it('sends store_gps=false by default', async () => {
    wrap(<DetectionWorkspace samples={[]} />)
    const user = userEvent.setup()
    await user.upload(screen.getByTestId('file-input'), pngFile())
    await screen.findByText(/ready to analyze/i)
    await user.click(screen.getByRole('button', { name: /analyze image/i }))
    await screen.findByTestId('results-panel')
    expect((calls('POST', '/inspections')[0][1]?.body as FormData).get('store_gps')).toBe('false')
    expect(screen.queryByTestId('gps-status')).not.toBeInTheDocument()
  })
})

describe('landing page', () => {
  it('shows verifiable model facts, no fabricated operational figures', () => {
    const { container } = render(<PlatformShowcase />)
    expect(container.textContent).toMatch(/Crack · Pothole/)
    expect(container.textContent).toMatch(/0\.54/)
    expect(container.textContent).toMatch(/Urban waste detection.*Not available/)
    for (const re of NO_DEMO) expect(container.textContent).not.toMatch(re)
  })
})

describe('cache isolation across users', () => {
  it('never shows the previous user statistics after a switch', async () => {
    const { rerender } = wrap(<DashboardOverview />)
    await screen.findByTestId('kpis')
    auth.userId = 'user-B'
    setRoutes({ 'GET /inspections/stats': () => jsonResponse({ ...STATS, total_inspections: 0, inference_ms: null }) })
    // a fresh mount (new session) resolves the new user and must not reuse A's cache
    await act(async () => {
      rerender(<SWRConfig value={{ provider: () => new Map(), dedupingInterval: 0 }}><div /></SWRConfig>)
    })
    wrap(<DashboardOverview />)
    expect(await screen.findByTestId('dashboard-empty')).toBeInTheDocument()
    const last = calls('GET', '/inspections/stats').at(-1)
    expect(new Headers(last?.[1]?.headers).get('Authorization')).toBe('Bearer token-user-B')
  })
})
