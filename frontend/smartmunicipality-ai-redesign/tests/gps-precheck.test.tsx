import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { SWRConfig } from 'swr'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('@/lib/api/auth-token', () => ({
  getAccessToken: vi.fn(async () => 'test-access-token'),
  refreshAccessToken: vi.fn(async () => null),
  getCurrentUserId: vi.fn(async () => 'user-A'),
  onAuthUserChange: vi.fn(() => () => {}),
}))

import { DetectionWorkspace } from '@/components/detection/detection-workspace'
import { PARIS, jpegBytes, pngBytes, tiffWithGps } from './exif-builders'
import { HEALTH_OK, INSPECTION_CREATED, METADATA, jsonResponse } from './fixtures'

const DETECTED = 'GPS coordinates detected.'
const MISSING = 'No GPS EXIF data found in this image. Its location will not appear on the City Map.'

const fetchMock = vi.fn<typeof fetch>()
const posts = () => fetchMock.mock.calls.filter(([, i]) => i?.method === 'POST')

beforeEach(() => {
  vi.stubEnv('NEXT_PUBLIC_API_BASE_URL', 'http://localhost:8000')
  vi.stubGlobal('fetch', fetchMock)
  fetchMock.mockReset()
  fetchMock.mockImplementation(async (input, init) => {
    const url = String(input)
    if (url.endsWith('/health')) return jsonResponse(HEALTH_OK)
    if (url.endsWith('/model/metadata')) return jsonResponse(METADATA)
    if (url.endsWith('/inspections') && init?.method === 'POST') return jsonResponse(INSPECTION_CREATED, 201)
    if (url.includes('/inspections?')) return jsonResponse({ items: [], total: 0, page: 1, page_size: 20 })
    throw new Error(`unexpected request ${init?.method ?? 'GET'} ${url}`)
  })
})

const FILES = {
  jpegWithGps: () => new File([jpegBytes(tiffWithGps(PARIS))], 'paris.jpg', { type: 'image/jpeg' }),
  jpegWithout: () => new File([jpegBytes()], 'plain.jpg', { type: 'image/jpeg' }),
  pngWithGps: () => new File([pngBytes(tiffWithGps(PARIS))], 'paris.png', { type: 'image/png' }),
  pngWithout: () => new File([pngBytes()], 'screenshot.png', { type: 'image/png' }),
}

async function setup(file: File, tick: boolean) {
  render(
    <SWRConfig value={{ provider: () => new Map(), dedupingInterval: 0 }}>
      <DetectionWorkspace samples={[]} />
    </SWRConfig>,
  )
  const user = userEvent.setup()
  await user.upload(screen.getByTestId('file-input'), file)
  await screen.findByText(/ready to analyze/i)
  if (tick) await user.click(screen.getByRole('checkbox', { name: /save photo gps location/i }))
  return user
}

describe('GPS EXIF pre-check before upload', () => {
  it.each([
    ['JPEG', FILES.jpegWithGps],
    ['PNG', FILES.pngWithGps],
  ])('%s with GPS: shows "GPS coordinates detected." with the real coordinates', async (_t, make) => {
    await setup(make(), true)
    const msg = await screen.findByText(DETECTED)
    expect(msg.closest('[data-gps]')).toHaveAttribute('data-gps', 'found')
    expect(screen.getByTestId('gps-precheck')).toHaveTextContent('(48.85833, 2.29444)')
    expect(screen.queryByText(MISSING)).not.toBeInTheDocument()
    expect(posts()).toHaveLength(0) // the check is local: nothing uploaded
  })

  it.each([
    ['JPEG', FILES.jpegWithout],
    ['PNG', FILES.pngWithout],
  ])('%s without GPS: shows the City Map warning and never invents coordinates', async (_t, make) => {
    await setup(make(), true)
    const msg = await screen.findByText(MISSING)
    expect(msg.closest('[data-gps]')).toHaveAttribute('data-gps', 'missing')
    expect(screen.queryByText(DETECTED)).not.toBeInTheDocument()
    expect(screen.getByTestId('gps-precheck').textContent).not.toMatch(/\d+\.\d{3,}/)
  })

  it('option unticked: no GPS message at all (current behaviour)', async () => {
    await setup(FILES.jpegWithGps(), false)
    await screen.findByText(/ready to analyze/i)
    expect(screen.queryByTestId('gps-precheck')).not.toBeInTheDocument()
    expect(screen.queryByText(DETECTED)).not.toBeInTheDocument()
    expect(screen.queryByText(MISSING)).not.toBeInTheDocument()
  })

  it('updates the message when the image is replaced', async () => {
    const user = await setup(FILES.jpegWithGps(), true)
    await screen.findByText(DETECTED)
    await user.upload(screen.getByTestId('file-input'), FILES.pngWithout())
    expect(await screen.findByText(MISSING)).toBeInTheDocument()
    expect(screen.queryByText(DETECTED)).not.toBeInTheDocument()
  })

  it('does not block the analysis when the image has no GPS (one POST, store_gps=true)', async () => {
    const user = await setup(FILES.jpegWithout(), true)
    await screen.findByText(MISSING)
    const analyze = screen.getByRole('button', { name: /analyze image/i })
    expect(analyze).toBeEnabled()
    await user.click(analyze)
    await screen.findByTestId('results-panel')
    expect(posts()).toHaveLength(1)
    expect((posts()[0][1]?.body as FormData).get('store_gps')).toBe('true')
    expect(((posts()[0][1]?.body as FormData).get('file') as File).name).toBe('plain.jpg') // sent unchanged
  })

  it('keeps the current analysis flow when unticked (one POST, store_gps=false)', async () => {
    const user = await setup(FILES.pngWithGps(), false)
    await user.click(screen.getByRole('button', { name: /analyze image/i }))
    await screen.findByTestId('results-panel')
    expect(posts()).toHaveLength(1)
    expect((posts()[0][1]?.body as FormData).get('store_gps')).toBe('false')
    expect(screen.getAllByTestId('overlay-region')).toHaveLength(2)
  })
})
