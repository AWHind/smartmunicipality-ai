import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { SWRConfig } from 'swr'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('@/lib/api/auth-token', () => ({
  getAccessToken: vi.fn(async () => 'test-access-token'),
  refreshAccessToken: vi.fn(async () => null),
  getCurrentUserId: vi.fn(async () => 'user-A'),
  onAuthUserChange: vi.fn(() => () => {}),
}))

import { AnalysisHistory } from '@/app/dashboard/history/report-export'
import { DetectionWorkspace } from '@/components/detection/detection-workspace'
import { HISTORY_KEY, readHistory } from '@/lib/history'
import { HEALTH_DEGRADED, HEALTH_OK, INSPECTION_CREATED, METADATA, jsonResponse, pngFile, summaryOf } from './fixtures'

type Route = (init?: RequestInit) => Response | Promise<Response>

const fetchMock = vi.fn<typeof fetch>()
let createRoute: Route
let healthBody = HEALTH_OK
let annotatedRoute: Route

function installFetch() {
  fetchMock.mockImplementation(async (input, init) => {
    const url = String(input)
    const method = init?.method ?? 'GET'
    if (url.endsWith('/health')) return jsonResponse(healthBody)
    if (url.endsWith('/model/metadata')) return jsonResponse(METADATA)
    if (url.endsWith('/inspections') && method === 'POST') return createRoute(init)
    if (/\/inspections\/\d+\/mask$/.test(url)) {
      return new Response(new Uint8Array([137, 80, 78, 71]), { headers: { 'Content-Type': 'image/png' } })
    }
    if (/\/inspections\/\d+\/annotated$/.test(url)) return annotatedRoute(init)
    if (url.includes('/inspections?')) return jsonResponse({ items: [summaryOf(12)], total: 1, page: 1, page_size: 20 })
    throw new Error(`unexpected request ${method} ${url}`)
  })
}

const calls = (pred: (url: string, method: string) => boolean) =>
  fetchMock.mock.calls.filter(([u, i]) => pred(String(u), i?.method ?? 'GET'))
const createCalls = () => calls((u, m) => u.endsWith('/inspections') && m === 'POST')
const statelessCalls = () => calls((u) => u.includes('/predict'))

function renderWorkspace(withHistory = false) {
  return render(
    <SWRConfig value={{ provider: () => new Map(), dedupingInterval: 0 }}>
      <DetectionWorkspace samples={[]} />
      {withHistory && <AnalysisHistory />}
    </SWRConfig>,
  )
}

async function selectImage(file = pngFile()) {
  const user = userEvent.setup()
  await user.upload(screen.getByTestId('file-input'), file)
  await screen.findByText(/ready to analyze/i)
  return user
}

beforeEach(() => {
  vi.stubEnv('NEXT_PUBLIC_API_BASE_URL', 'http://localhost:8000')
  vi.stubGlobal('fetch', fetchMock)
  fetchMock.mockReset()
  healthBody = HEALTH_OK
  createRoute = () => jsonResponse(INSPECTION_CREATED, 201)
  annotatedRoute = () => new Response(new Uint8Array([137, 80, 78, 71]), { headers: { 'Content-Type': 'image/png' } })
  installFetch()
})

describe('persistent road analysis', () => {
  it('starts empty: nothing to analyze, no result', () => {
    renderWorkspace()
    expect(screen.getByText('No image selected')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /analyze image/i })).toBeDisabled()
    expect(screen.queryByTestId('results-panel')).not.toBeInTheDocument()
  })

  it('makes exactly one authenticated POST /inspections and no /predict call', async () => {
    renderWorkspace()
    const user = await selectImage()
    await user.click(screen.getByRole('button', { name: /analyze image/i }))
    await screen.findByTestId('results-panel')

    expect(createCalls()).toHaveLength(1)
    expect(statelessCalls()).toHaveLength(0)
    const [url, init] = createCalls()[0]
    expect(url).toBe('http://localhost:8000/inspections')
    expect((init?.body as FormData).get('task')).toBe('road')
    expect(new Headers(init?.headers).get('Authorization')).toBe('Bearer test-access-token')
  })

  it('displays the returned inspection: regions, statistics, timings, saved id', async () => {
    renderWorkspace()
    const user = await selectImage()
    await user.click(screen.getByRole('button', { name: /analyze image/i }))

    const panel = await screen.findByTestId('results-panel')
    expect(within(panel).getByTestId('region-count')).toHaveTextContent('2')
    expect(within(panel).getByTestId('inference-ms')).toHaveTextContent('311 ms')
    expect(within(panel).getByText('4.56%')).toBeInTheDocument() // pothole share from class_stats
    expect(within(panel).getByText('R1-fp32-125c50ee')).toBeInTheDocument()
    expect(screen.getByTestId('saved-badge')).toHaveTextContent('Saved #12 · R1-fp32-125c50ee')
    expect(screen.getAllByTestId('overlay-region')).toHaveLength(2)
    expect(screen.getByText('x64 y48 · 128×96px · 4.00% · 4 pts')).toBeInTheDocument()
    await user.click(screen.getByRole('checkbox', { name: 'Crack' }))
    expect(screen.getAllByTestId('overlay-region')).toHaveLength(1)
  })

  it('labels a deduplicated response as an existing inspection', async () => {
    createRoute = () => jsonResponse({ ...INSPECTION_CREATED, deduplicated: true }, 200)
    renderWorkspace()
    const user = await selectImage()
    await user.click(screen.getByRole('button', { name: /analyze image/i }))
    expect(await screen.findByTestId('saved-badge')).toHaveTextContent('Saved #12 (existing)')
  })

  it('never writes the result, image or mask to localStorage', async () => {
    renderWorkspace()
    const user = await selectImage()
    await user.click(screen.getByRole('button', { name: /analyze image/i }))
    await screen.findByTestId('results-panel')
    expect(readHistory()).toHaveLength(0)
    expect(window.localStorage.getItem(HISTORY_KEY)).toBeNull()
    expect(window.localStorage.length).toBe(0)
  })

  it('loads the stored mask only when the Mask view is opened (GET, no new inference)', async () => {
    renderWorkspace()
    const user = await selectImage()
    await user.click(screen.getByRole('button', { name: /analyze image/i }))
    await screen.findByTestId('results-panel')
    expect(calls((u) => u.endsWith('/mask'))).toHaveLength(0)

    await user.click(screen.getByRole('tab', { name: 'Mask' }))
    expect(await screen.findByRole('img', { name: /class mask stored/i })).toBeInTheDocument()
    const maskCalls = calls((u) => u.endsWith('/inspections/12/mask'))
    expect(maskCalls).toHaveLength(1)
    expect(new Headers(maskCalls[0][1]?.headers).get('Authorization')).toBe('Bearer test-access-token')
    await user.click(screen.getByRole('tab', { name: 'Mask' }))
    expect(calls((u) => u.endsWith('/mask'))).toHaveLength(1) // reused, not refetched
    expect(calls((u) => u.endsWith('/annotated'))).toHaveLength(0)
    expect(createCalls()).toHaveLength(1)
  })

  it('renders the Annotated view from the stored inspection (GET /annotated, no new inference)', async () => {
    renderWorkspace()
    const user = await selectImage()
    await user.click(screen.getByRole('button', { name: /analyze image/i }))
    await screen.findByTestId('results-panel')
    const tab = screen.getByRole('tab', { name: 'Annotated' })
    expect(tab).not.toHaveAttribute('aria-disabled', 'true')
    await user.click(tab)
    expect(await screen.findByRole('img', { name: /annotated by the api/i })).toBeInTheDocument()
    const annotatedCalls = calls((u) => u.endsWith('/inspections/12/annotated'))
    expect(annotatedCalls).toHaveLength(1)
    expect(new Headers(annotatedCalls[0][1]?.headers).get('Authorization')).toBe('Bearer test-access-token')
    await user.click(screen.getByRole('tab', { name: 'Compare' }))
    expect(screen.getByText(/server overlay of the stored mask/i)).toBeInTheDocument()
    expect(calls((u) => u.endsWith('/annotated'))).toHaveLength(1) // reused
    expect(createCalls()).toHaveLength(1)
    expect(statelessCalls()).toHaveLength(0)
  })

  it('shows the API error for the annotated view and falls back to the stored mask in Compare', async () => {
    annotatedRoute = () =>
      jsonResponse({ code: 'ANNOTATION_UNAVAILABLE', message: 'Rendu annoté indisponible.', detail: null }, 503)
    renderWorkspace()
    const user = await selectImage()
    await user.click(screen.getByRole('button', { name: /analyze image/i }))
    await screen.findByTestId('results-panel')
    await user.click(screen.getByRole('tab', { name: 'Annotated' }))
    await vi.waitFor(() => expect(calls((u) => u.endsWith('/annotated'))).toHaveLength(1))
    expect(screen.queryByRole('img', { name: /annotated by the api/i })).not.toBeInTheDocument()
    expect(await screen.findByText(/indisponible|unavailable|503/i)).toBeInTheDocument()
    await user.click(screen.getByRole('tab', { name: 'Compare' }))
    expect(await screen.findByText('Stored class mask')).toBeInTheDocument()
    expect(calls((u) => u.endsWith('/annotated'))).toHaveLength(1) // not retried in a loop
  })

  it('disables the Annotated tab when the API reports annotated_images=false', async () => {
    healthBody = { ...HEALTH_OK, features: { annotated_images: false } }
    renderWorkspace()
    const user = await selectImage()
    await user.click(screen.getByRole('button', { name: /analyze image/i }))
    await screen.findByTestId('results-panel')
    await vi.waitFor(() =>
      expect(screen.getByRole('tab', { name: 'Annotated' })).toHaveAttribute('aria-disabled', 'true'),
    )
    expect(calls((u) => u.endsWith('/annotated'))).toHaveLength(0)
  })

  it('sends a single request when Analyze is clicked repeatedly', async () => {
    let release!: () => void
    createRoute = () => new Promise((resolve) => (release = () => resolve(jsonResponse(INSPECTION_CREATED, 201))))
    renderWorkspace()
    const user = await selectImage()
    const button = screen.getByRole('button', { name: /analyze image/i })
    await user.click(button)
    await user.dblClick(button)
    expect(await screen.findByRole('button', { name: /analyzing/i })).toBeDisabled()
    expect(createCalls()).toHaveLength(1)
    release()
    await screen.findByTestId('results-panel')
    expect(createCalls()).toHaveLength(1)
  })

  it.each([
    [400, { code: 'INVALID_IMAGE', message: 'Image invalide.' }, /could not read this file as an image/i],
    [401, { code: 'UNAUTHORIZED', message: 'Jeton expiré.', detail: { reason: 'expired' } }, /sign in again/i],
    [503, { code: 'PERSISTENCE_DISABLED', message: 'x' }, /saving inspections is not enabled.*nothing was saved/i],
    [503, { code: 'PERSISTENCE_UNAVAILABLE', message: 'x' }, /database is unavailable.*nothing was saved/i],
    [503, { code: 'MODEL_NOT_LOADED', message: 'x' }, /model is not loaded/i],
  ])('HTTP %i %o: shows the error, no result, no fallback, nothing recorded', async (status, body, message) => {
    createRoute = () => jsonResponse(body, status)
    renderWorkspace()
    const user = await selectImage()
    await user.click(screen.getByRole('button', { name: /analyze image/i }))
    expect(await screen.findByText(message)).toBeInTheDocument()
    expect(screen.queryByTestId('results-panel')).not.toBeInTheDocument()
    expect(screen.queryByTestId('saved-badge')).not.toBeInTheDocument()
    expect(statelessCalls()).toHaveLength(0) // no silent non-persistent fallback
    expect(readHistory()).toHaveLength(0)
  })

  it('allows a retry after a failure', async () => {
    createRoute = () => Promise.reject(new TypeError('Failed to fetch'))
    renderWorkspace()
    const user = await selectImage()
    await user.click(screen.getByRole('button', { name: /analyze image/i }))
    expect(await screen.findByText(/cannot reach the inference api/i)).toBeInTheDocument()
    createRoute = () => jsonResponse(INSPECTION_CREATED, 201)
    await user.click(screen.getByRole('button', { name: /retry analysis/i }))
    await screen.findByTestId('results-panel')
    expect(createCalls()).toHaveLength(2)
  })

  it('refreshes the persisted history after a successful analysis', async () => {
    renderWorkspace(true)
    await screen.findAllByTestId('history-row')
    const listCalls = () => calls((u) => u.includes('/inspections?')).length
    const before = listCalls()
    const user = await selectImage()
    await user.click(screen.getByRole('button', { name: /analyze image/i }))
    await screen.findByTestId('results-panel')
    await vi.waitFor(() => expect(listCalls()).toBeGreaterThan(before))
  })

  it('rejects unsupported or oversized files before any upload', async () => {
    renderWorkspace()
    const user = userEvent.setup({ applyAccept: false })
    await user.upload(screen.getByTestId('file-input'), pngFile('doc.gif', 10, 'image/gif'))
    await user.upload(screen.getByTestId('file-input'), pngFile('big.png', 15 * 1024 * 1024 + 1))
    expect(screen.getByText('No image selected')).toBeInTheDocument()
    expect(createCalls()).toHaveLength(0)
  })

  it('removes and replaces the image', async () => {
    renderWorkspace()
    const user = await selectImage()
    await user.click(screen.getByRole('button', { name: /analyze image/i }))
    await screen.findByTestId('results-panel')
    await user.upload(screen.getByTestId('file-input'), pngFile('other.png'))
    await screen.findByText('other.png')
    expect(screen.queryByTestId('results-panel')).not.toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: /remove image/i }))
    expect(screen.getByText('No image selected')).toBeInTheDocument()
  })

  it('warns when the model is not loaded (degraded health)', async () => {
    healthBody = HEALTH_DEGRADED
    renderWorkspace()
    expect(await screen.findByText('Model not loaded')).toBeInTheDocument()
  })

  it('disables analysis when no API URL is configured', async () => {
    vi.stubEnv('NEXT_PUBLIC_API_BASE_URL', '')
    renderWorkspace()
    expect(screen.getByText('Inference API not configured')).toBeInTheDocument()
    await selectImage()
    expect(screen.getByRole('button', { name: /analyze image/i })).toBeDisabled()
    expect(fetchMock).not.toHaveBeenCalled()
  })
})
