/**
 * Mission features: severity suggestion (distinct from the manual severity), teams & assignment
 * (gated by /health features.teams), profile display name, auth consistency, auth-mode guard.
 * Every request goes to a mocked fetch: nothing reaches a real API or database.
 */
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { SWRConfig } from 'swr'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const nav = vi.hoisted(() => ({ params: new URLSearchParams(), replace: vi.fn() }))
const supa = vi.hoisted(() => ({ getUser: vi.fn(), updateUser: vi.fn() }))
const toasts = vi.hoisted(() => ({ success: vi.fn(), error: vi.fn(), info: vi.fn() }))

vi.mock('@/lib/api/auth-token', () => ({
  getAccessToken: vi.fn(async () => 'token-user-A'),
  refreshAccessToken: vi.fn(async () => null),
  getCurrentUserId: vi.fn(async () => 'user-A'),
  onAuthUserChange: vi.fn(() => () => {}),
}))
vi.mock('next/navigation', () => ({
  useRouter: () => ({ replace: nav.replace, push: vi.fn(), refresh: vi.fn() }),
  usePathname: () => '/dashboard/anomalies',
  useSearchParams: () => nav.params,
}))
vi.mock('@/lib/supabase/client', () => ({ createClient: () => ({ auth: supa }) }))
vi.mock('@/lib/supabase/config', () => ({ isSupabaseConfigured: () => true }))
vi.mock('sonner', () => ({ toast: toasts }))

import { AnomaliesManager } from '@/components/anomalies/anomalies-manager'
import { AnalyticsView } from '@/components/dashboard/analytics-view'
import { AuthConsistencyBanner } from '@/components/dashboard/auth-consistency'
import { ProfileCard, validateDisplayName } from '@/components/dashboard/profile-card'
import { TeamsCard, validateTeamName } from '@/components/dashboard/teams-card'
import { ResultsPanel } from '@/components/detection/results-panel'
import { getAuthMode, isLocalAuthRefused } from '@/lib/auth-mode'
import { normalizeInspection } from '@/lib/api/client'
import type { HealthResponse, InspectionDetail, InspectionStats, SeveritySuggestion, Team } from '@/lib/api/types'
import { HEALTH_OK, INSPECTION_CREATED, METADATA, jsonResponse, summaryOf } from './fixtures'

const SUGGESTION: SeveritySuggestion = {
  level: 'high',
  rule_version: 'r1-heuristic-1',
  reasons: ['Potholes cover 1.20% of the image (≥ 1.00%).'],
  factors: { pothole_pixel_ratio: 0.012 },
}
const DETAIL: InspectionDetail = {
  ...INSPECTION_CREATED,
  id: 3,
  original_filename: 'paris.jpg',
  suggested_severity: 'high',
  suggested_severity_detail: SUGGESTION,
  assignment: null,
}
const TEAM: Team = { id: 7, name: 'North crew', active: true, open_assignments: 0, created_at: '2026-11-25T10:00:00Z', updated_at: '2026-11-25T10:00:00Z' }
const HEALTH_V4: HealthResponse = { ...HEALTH_OK, auth_mode: 'supabase', schema_version: 4, features: { teams: true, annotated_images: true } }
const HEALTH_V3: HealthResponse = { ...HEALTH_OK, auth_mode: 'supabase', schema_version: 3, features: { teams: false, annotated_images: true } }

type Handler = (url: URL, init?: RequestInit) => Response | Promise<Response>
const fetchMock = vi.fn<typeof fetch>()
let routes: Record<string, Handler>

function setRoutes(overrides: Record<string, Handler> = {}) {
  routes = {
    'GET /health': () => jsonResponse(HEALTH_V4),
    'GET /model/metadata': () => jsonResponse(METADATA),
    'GET /inspections': () => jsonResponse({ items: [summaryOf(3, { suggested_severity: 'high' })], total: 1, page: 1, page_size: 20 }),
    'GET /inspections/3': () => jsonResponse(DETAIL),
    'GET /inspections/3/image': () => new Response(new Uint8Array([1, 2, 3]), { headers: { 'Content-Type': 'image/jpeg' } }),
    'PATCH /inspections/3': (_u, init) => jsonResponse({ ...DETAIL, ...JSON.parse(String(init?.body)) }),
    'GET /teams': () => jsonResponse({ items: [TEAM] }),
    'PUT /inspections/3/assignment': () =>
      jsonResponse({
        inspection_id: 3,
        status: 'assigned',
        current: { id: 1, team_id: 7, team_name: 'North crew', assigned_by: 'user-A', assigned_at: '2026-11-25T11:00:00Z', ended_at: null, note: null },
        history: [],
      }),
    ...overrides,
  }
}

beforeEach(() => {
  vi.stubEnv('NEXT_PUBLIC_API_BASE_URL', 'http://localhost:8000')
  vi.stubGlobal('fetch', fetchMock)
  fetchMock.mockReset()
  Object.values(toasts).forEach((t) => t.mockReset())
  supa.getUser.mockReset()
  supa.updateUser.mockReset()
  nav.params = new URLSearchParams()
  setRoutes()
  fetchMock.mockImplementation(async (input, init) => {
    const url = new URL(String(input))
    const key = `${init?.method ?? 'GET'} ${url.pathname}`
    const handler = routes[key]
    if (!handler) throw new Error(`unexpected ${key}`)
    return handler(url, init)
  })
})
afterEach(() => vi.unstubAllEnvs())

const calls = (method: string, path: string) =>
  fetchMock.mock.calls.filter(([u, i]) => (i?.method ?? 'GET') === method && new URL(String(u)).pathname === path)

function wrap(node: React.ReactNode) {
  return render(<SWRConfig value={{ provider: () => new Map(), dedupingInterval: 0 }}>{node}</SWRConfig>)
}

async function openDrawer() {
  nav.params = new URLSearchParams('inspection=3')
  wrap(<AnomaliesManager />)
  const drawer = await screen.findByTestId('inspection-drawer')
  await within(drawer).findByRole('combobox', { name: 'Status' })
  return drawer
}

/* ------------------------------------------------------------------ severity suggestion */
describe('automatic severity suggestion', () => {
  it('is shown apart from the manual severity and only saved after an explicit Save', async () => {
    const drawer = await openDrawer()
    const box = within(drawer).getByTestId('severity-suggestion')
    expect(box).toHaveTextContent('Suggested: High')
    expect(box).toHaveTextContent('rule r1-heuristic-1')
    expect(box).toHaveTextContent('Potholes cover 1.20%')
    const select = within(drawer).getByRole('combobox', { name: 'Severity (manual)' })
    expect(select).toHaveValue('none') // nothing validated yet
    const user = userEvent.setup()
    await user.click(within(box).getByRole('button', { name: /use suggestion/i }))
    expect(select).toHaveValue('high')
    expect(calls('PATCH', '/inspections/3')).toHaveLength(0) // applying does not save
    await user.click(within(drawer).getByRole('button', { name: /save changes/i }))
    await vi.waitFor(() => expect(calls('PATCH', '/inspections/3')).toHaveLength(1))
    expect(JSON.parse(String(calls('PATCH', '/inspections/3')[0][1]?.body))).toEqual({ severity: 'high' })
  })

  it('appears as a dashed "Suggested" badge in the list when no severity is validated', async () => {
    wrap(<AnomaliesManager />)
    const row = await screen.findByTestId('inspection-row')
    expect(row).toHaveTextContent('Suggested: High')
  })

  it('is carried into the Road result panel from POST /inspections', () => {
    const result = normalizeInspection({ ...INSPECTION_CREATED, suggested_severity_detail: SUGGESTION }, 400)
    render(<ResultsPanel result={result} classes={[]} />)
    const box = screen.getByTestId('results-suggestion')
    expect(box).toHaveTextContent('Suggested: High')
    expect(box).toHaveTextContent(/validate the severity manually/i)
  })

  it('has its own analytics chart, separate from the manual severity chart', async () => {
    const stats: InspectionStats = {
      total_inspections: 2, distinct_images: 2, inspections_with_regions: 2, regions_total: 3,
      regions_by_class: { crack: 2, pothole: 1 }, inspections_by_class: { crack: 2, pothole: 1 },
      status_counts: { new: 2, in_review: 0, confirmed: 0, false_positive: 0, assigned: 0, resolved: 0 },
      severity_counts: { low: 0, medium: 0, high: 0, critical: 0, unset: 2 },
      suggested_severity_counts: { low: 1, medium: 0, high: 1, critical: 0, none: 0 },
      inference_ms: null, first_inspection_at: null, last_inspection_at: null, location_storage: false, located_inspections: null,
    }
    setRoutes({
      'GET /inspections/stats': () => jsonResponse(stats),
      'GET /inspections/trends': () => jsonResponse({ bucket: 'day', timezone: 'UTC', points: [] }),
    })
    wrap(<AnalyticsView />)
    expect(await screen.findByTestId('suggested-severity-chart')).toBeInTheDocument()
    expect(screen.getByTestId('severity-chart')).toBeInTheDocument()
    expect(screen.getByText('Severity (automatic suggestion)')).toBeInTheDocument()
  })
})

/* ------------------------------------------------------------------ teams & assignment */
describe('team assignment', () => {
  it('assigns the inspection to one of the user teams with PUT and the user token', async () => {
    const drawer = await openDrawer()
    const panel = within(drawer).getByRole('region', { name: 'Team assignment' })
    const select = await within(panel).findByRole('combobox', { name: 'Team' })
    const user = userEvent.setup()
    await user.selectOptions(select, '7')
    await user.click(within(panel).getByRole('button', { name: /assign team/i }))
    await vi.waitFor(() => expect(calls('PUT', '/inspections/3/assignment')).toHaveLength(1))
    const [, init] = calls('PUT', '/inspections/3/assignment')[0]
    expect(JSON.parse(String(init?.body))).toEqual({ team_id: 7 })
    expect(new Headers(init?.headers).get('Authorization')).toBe('Bearer token-user-A')
    await vi.waitFor(() => expect(toasts.success).toHaveBeenCalledWith('Assigned to North crew'))
  })

  it('explains that migration 4 is needed and calls no team route before it', async () => {
    setRoutes({ 'GET /health': () => jsonResponse(HEALTH_V3) })
    const drawer = await openDrawer()
    expect(await within(drawer).findByTestId('teams-unavailable')).toHaveTextContent(/schema 4 \(current: 3\)/)
    expect(calls('GET', '/teams')).toHaveLength(0)
  })

  it('lists, creates and reports duplicate teams in Settings', async () => {
    setRoutes({
      'POST /teams': (_u, init) =>
        JSON.parse(String(init?.body)).name === 'North crew'
          ? jsonResponse({ code: 'TEAM_EXISTS', message: 'Une équipe porte déjà ce nom.', detail: null }, 409)
          : jsonResponse({ ...TEAM, id: 8, name: JSON.parse(String(init?.body)).name }, 201),
    })
    wrap(<TeamsCard />)
    expect(await screen.findByTestId('team-row')).toHaveTextContent('North crew')
    expect(calls('GET', '/teams')[0][0]).toContain('include_inactive=true')
    const user = userEvent.setup()
    const input = screen.getByRole('textbox', { name: 'New team name' })
    await user.type(input, 'North crew')
    await user.click(screen.getByRole('button', { name: /add team/i }))
    expect(await screen.findByRole('alert')).toBeInTheDocument()
    expect(toasts.success).not.toHaveBeenCalled()
    await user.clear(input)
    await user.type(input, 'South crew')
    await user.click(screen.getByRole('button', { name: /add team/i }))
    await vi.waitFor(() => expect(toasts.success).toHaveBeenCalledWith('Team “South crew” created'))
  })

  it('shows the Settings card as unavailable on schema 3', async () => {
    setRoutes({ 'GET /health': () => jsonResponse(HEALTH_V3) })
    wrap(<TeamsCard />)
    expect(await screen.findByTestId('teams-unavailable')).toHaveTextContent(/migrate apply/)
    expect(calls('GET', '/teams')).toHaveLength(0)
  })

  it('validates team names like the backend', () => {
    expect(validateTeamName('  North   crew ')).toBeNull()
    expect(validateTeamName('x')).toMatch(/at least/)
    expect(validateTeamName('a'.repeat(81))).toMatch(/at most/)
    expect(validateTeamName('<b>crew')).toMatch(/not allowed/)
  })
})

/* ------------------------------------------------------------------ profile */
describe('profile', () => {
  const USER = {
    id: 'user-A', email: 'a@example.test', user_metadata: { display_name: 'Alice' },
    app_metadata: { provider: 'email' }, last_sign_in_at: '2026-11-25T10:00:00Z', created_at: '2026-11-01T10:00:00Z',
  }

  it('shows the real Supabase account and saves a valid display name', async () => {
    supa.getUser.mockResolvedValue({ data: { user: USER }, error: null })
    supa.updateUser.mockResolvedValue({ data: { user: { ...USER, user_metadata: { display_name: 'Alice B' } } }, error: null })
    wrap(<ProfileCard localMode={false} />)
    const input = await screen.findByRole('textbox', { name: 'Display name' })
    expect(input).toHaveValue('Alice')
    expect(screen.getByText('a@example.test')).toBeInTheDocument()
    const save = screen.getByRole('button', { name: 'Save' })
    expect(save).toBeDisabled() // unchanged
    const user = userEvent.setup()
    await user.clear(input)
    await user.type(input, '  Alice B ')
    await user.click(save)
    await vi.waitFor(() => expect(supa.updateUser).toHaveBeenCalledWith({ data: { display_name: 'Alice B' } }))
    expect(toasts.success).toHaveBeenCalledWith('Display name updated')
  })

  it('rejects an invalid name without calling Supabase, and reports a Supabase failure', async () => {
    supa.getUser.mockResolvedValue({ data: { user: USER }, error: null })
    supa.updateUser.mockResolvedValue({ data: { user: null }, error: new Error('network') })
    wrap(<ProfileCard localMode={false} />)
    const input = await screen.findByRole('textbox', { name: 'Display name' })
    const user = userEvent.setup()
    await user.clear(input)
    await user.type(input, 'x')
    await user.click(screen.getByRole('button', { name: 'Save' }))
    expect(await screen.findByRole('alert')).toHaveTextContent(/at least 2/)
    expect(supa.updateUser).not.toHaveBeenCalled()
    await user.clear(input)
    await user.type(input, 'Valid name')
    await user.click(screen.getByRole('button', { name: 'Save' }))
    expect(await screen.findByRole('alert')).toHaveTextContent(/could not save/i)
    expect(toasts.success).not.toHaveBeenCalled()
  })

  it('has nothing to edit in local mode', () => {
    wrap(<ProfileCard localMode />)
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument()
    expect(supa.getUser).not.toHaveBeenCalled()
  })

  it('validates display names', () => {
    expect(validateDisplayName(' Al ')).toBeNull()
    expect(validateDisplayName('a'.repeat(61))).toMatch(/at most/)
    expect(validateDisplayName('a\u0001b')).toMatch(/not allowed/)
  })
})

/* ------------------------------------------------------------------ auth consistency */
describe('authentication consistency', () => {
  it('warns when the API ignores sign-ins while the frontend uses Supabase', async () => {
    setRoutes({ 'GET /health': () => jsonResponse({ ...HEALTH_OK, auth_mode: 'local' }) })
    wrap(<AuthConsistencyBanner frontendLocal={false} />)
    expect(await screen.findByTestId('auth-mismatch')).toHaveTextContent(/without authentication/i)
  })

  it('warns when the frontend is local but the API requires a session', async () => {
    setRoutes({ 'GET /health': () => jsonResponse({ ...HEALTH_OK, auth_mode: 'supabase' }) })
    wrap(<AuthConsistencyBanner frontendLocal />)
    expect(await screen.findByTestId('auth-mismatch')).toHaveTextContent(/sign-in required/i)
  })

  it('stays silent when both sides agree', async () => {
    wrap(<AuthConsistencyBanner frontendLocal={false} />)
    await vi.waitFor(() => expect(calls('GET', '/health')).toHaveLength(1))
    expect(screen.queryByTestId('auth-mismatch')).not.toBeInTheDocument()
  })

  it('ignores AUTH_MODE=local in a production build', () => {
    vi.stubEnv('AUTH_MODE', 'local')
    vi.stubEnv('NODE_ENV', 'development')
    expect(getAuthMode()).toBe('local')
    expect(isLocalAuthRefused()).toBe(false)
    vi.stubEnv('NODE_ENV', 'production')
    expect(getAuthMode()).toBe('supabase')
    expect(isLocalAuthRefused()).toBe(true)
    vi.stubEnv('AUTH_MODE', 'LOCALX')
    expect(getAuthMode()).toBe('supabase')
  })
})
