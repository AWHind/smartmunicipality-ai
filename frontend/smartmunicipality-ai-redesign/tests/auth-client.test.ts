import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('@/lib/api/auth-token', () => ({
  getAccessToken: vi.fn(),
  refreshAccessToken: vi.fn(),
}))

import { getAccessToken, refreshAccessToken } from '@/lib/api/auth-token'
import { ApiError, api, describeApiError, inspectionsApi } from '@/lib/api/client'
import { jsonResponse, pngFile } from './fixtures'

const fetchMock = vi.fn<typeof fetch>()
const getToken = vi.mocked(getAccessToken)
const refresh = vi.mocked(refreshAccessToken)

const PAGE = { items: [], total: 0, page: 1, page_size: 20 }
const UNAUTHORIZED = { code: 'UNAUTHORIZED', message: 'Jeton expiré.', detail: { reason: 'expired' } }

function authHeader(call: number) {
  return new Headers(fetchMock.mock.calls[call][1]?.headers).get('Authorization')
}

beforeEach(() => {
  vi.stubEnv('NEXT_PUBLIC_API_BASE_URL', 'http://localhost:8000')
  vi.stubGlobal('fetch', fetchMock)
  fetchMock.mockReset()
  getToken.mockReset().mockResolvedValue('token-A')
  refresh.mockReset().mockResolvedValue(null)
})

describe('authenticated inspection requests', () => {
  it('send the Supabase access token as a Bearer header', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse(PAGE))
    await inspectionsApi.list({ status: 'new', page: 2, q: '' })
    expect(fetchMock.mock.calls[0][0]).toBe('http://localhost:8000/inspections?status=new&page=2')
    expect(authHeader(0)).toBe('Bearer token-A')
  })

  it('send multipart uploads with task=road and the token', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse({ id: 1 }, 201))
    await inspectionsApi.create(pngFile())
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('http://localhost:8000/inspections')
    expect((init?.body as FormData).get('task')).toBe('road')
    expect(authHeader(0)).toBe('Bearer token-A')
  })

  it('send JSON for manual updates', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse({ id: 3 }))
    await inspectionsApi.update(3, { status: 'confirmed', severity: null })
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('http://localhost:8000/inspections/3')
    expect(init?.method).toBe('PATCH')
    expect(JSON.parse(init?.body as string)).toEqual({ status: 'confirmed', severity: null })
    expect(new Headers(init?.headers).get('Content-Type')).toBe('application/json')
    expect(authHeader(0)).toBe('Bearer token-A')
  })

  it('download protected image and mask as blobs (no token in the URL)', async () => {
    fetchMock
      .mockResolvedValueOnce(new Response(new Uint8Array([1, 2]), { headers: { 'Content-Type': 'image/jpeg' } }))
      .mockResolvedValueOnce(new Response(new Uint8Array([0]), { headers: { 'Content-Type': 'image/png' } }))
    expect((await inspectionsApi.image(7)).size).toBe(2)
    expect((await inspectionsApi.mask(7)).size).toBe(1)
    expect(fetchMock.mock.calls.map((c) => c[0])).toEqual([
      'http://localhost:8000/inspections/7/image',
      'http://localhost:8000/inspections/7/mask',
    ])
    expect(authHeader(1)).toBe('Bearer token-A')
    expect(String(fetchMock.mock.calls[0][0])).not.toContain('token')
  })

  it('send no Authorization header when nobody is signed in (backend decides)', async () => {
    getToken.mockResolvedValue(null)
    fetchMock.mockResolvedValueOnce(jsonResponse(PAGE))
    await inspectionsApi.list()
    expect(authHeader(0)).toBeNull()
  })

  it('refresh the session once on 401 and retry with the new token', async () => {
    refresh.mockResolvedValue('token-A2')
    fetchMock.mockResolvedValueOnce(jsonResponse(UNAUTHORIZED, 401)).mockResolvedValueOnce(jsonResponse(PAGE))
    await expect(inspectionsApi.list()).resolves.toEqual(PAGE)
    expect(fetchMock).toHaveBeenCalledTimes(2)
    expect(authHeader(0)).toBe('Bearer token-A')
    expect(authHeader(1)).toBe('Bearer token-A2')
  })

  it('surface a clear UNAUTHORIZED error when the session cannot be refreshed', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse(UNAUTHORIZED, 401))
    const error = await inspectionsApi.get(1).catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ status: 401, code: 'UNAUTHORIZED' })
    expect(describeApiError(error)).toMatch(/sign in again/i)
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it('do not loop when the refreshed token is still rejected', async () => {
    refresh.mockResolvedValue('token-A2')
    fetchMock.mockImplementation(async () => jsonResponse(UNAUTHORIZED, 401))
    await expect(inspectionsApi.list()).rejects.toMatchObject({ status: 401 })
    expect(fetchMock).toHaveBeenCalledTimes(2)
    expect(refresh).toHaveBeenCalledTimes(1)
  })

  it('report a foreign or missing inspection as not found', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse({ code: 'INSPECTION_NOT_FOUND', message: 'x', detail: { id: 9 } }, 404))
    const error = await inspectionsApi.get(9).catch((e: unknown) => e)
    expect(describeApiError(error)).toMatch(/does not exist or is not yours/i)
  })
})

describe('public routes and inference', () => {
  it('never attach a token to /health', async () => {
    fetchMock.mockImplementation(async () => jsonResponse({}))
    await api.health()
    expect(getToken).not.toHaveBeenCalled()
    expect(authHeader(0)).toBeNull()
  })

  it('attach the session token to /predict (required in production, PUBLIC_PREDICT=false)', async () => {
    fetchMock.mockImplementation(async () => jsonResponse({}))
    await api.predict(pngFile(), 'road').catch(() => undefined)
    expect(getToken).toHaveBeenCalledTimes(1)
    expect(authHeader(0)).toBe('Bearer token-A')
  })

  it('do not retry a 401 on public routes', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse(UNAUTHORIZED, 401))
    await expect(api.health()).rejects.toMatchObject({ status: 401 })
    expect(refresh).not.toHaveBeenCalled()
  })
})
