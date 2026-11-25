import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import {
  ApiError,
  ApiNotConfiguredError,
  ApiUnreachableError,
  analyzeRoadImage,
  api,
  describeApiError,
  getApiBaseUrl,
  isApiConfigured,
  normalizePrediction,
} from '@/lib/api/client'
import { HEALTH_OK, METADATA, PREDICTION, jsonResponse, pngFile } from './fixtures'

const fetchMock = vi.fn<typeof fetch>()

beforeEach(() => {
  vi.stubEnv('NEXT_PUBLIC_API_BASE_URL', 'http://localhost:8000/')
  vi.stubGlobal('fetch', fetchMock)
  fetchMock.mockReset()
})

afterEach(() => {
  vi.useRealTimers()
})

describe('configuration', () => {
  it('reads and normalizes NEXT_PUBLIC_API_BASE_URL', () => {
    expect(getApiBaseUrl()).toBe('http://localhost:8000')
    expect(isApiConfigured()).toBe(true)
  })

  it('refuses to call the API when the URL is not set', async () => {
    vi.stubEnv('NEXT_PUBLIC_API_BASE_URL', '')
    expect(isApiConfigured()).toBe(false)
    await expect(api.health()).rejects.toBeInstanceOf(ApiNotConfiguredError)
    expect(fetchMock).not.toHaveBeenCalled()
  })
})

describe('requests', () => {
  it('GET /health and /model/metadata on the configured base URL', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse(HEALTH_OK)).mockResolvedValueOnce(jsonResponse(METADATA))
    await expect(api.health()).resolves.toEqual(HEALTH_OK)
    await expect(api.modelMetadata()).resolves.toEqual(METADATA)
    expect(fetchMock.mock.calls.map((c) => c[0])).toEqual([
      'http://localhost:8000/health',
      'http://localhost:8000/model/metadata',
    ])
  })

  it('POST /predict sends the file and task=road as multipart form data', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse(PREDICTION))
    const file = pngFile()
    await api.predict(file, 'road')
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('http://localhost:8000/predict')
    expect(init?.method).toBe('POST')
    const body = init?.body as FormData
    expect(body.get('task')).toBe('road')
    expect((body.get('file') as File).name).toBe('road.png')
  })

  it('analyzeRoadImage uses /predict/visualize in JSON mode and measures the round trip', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse(PREDICTION))
    const result = await analyzeRoadImage(pngFile())
    expect(fetchMock.mock.calls[0][0]).toBe('http://localhost:8000/predict/visualize?response_format=json')
    expect(result.clientMs).toBeGreaterThanOrEqual(0)
    expect(result.annotatedPng).toBe('data:image/png;base64,iVBORw0KGgoANNOTATED')
  })
})

describe('errors', () => {
  it.each([
    [400, 'INVALID_IMAGE', /could not read this file/i],
    [400, 'TASK_NOT_SUPPORTED', /only road segmentation/i],
    [413, 'FILE_TOO_LARGE', /upload limit/i],
    [503, 'MODEL_NOT_LOADED', /model is not loaded/i],
  ])('maps HTTP %i %s to a typed error and a clear message', async (status, code, message) => {
    fetchMock.mockResolvedValueOnce(jsonResponse({ code, message: 'server message', detail: { reason: 'x' } }, status))
    const error = await api.predict(pngFile(), 'road').catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ status, code, detail: { reason: 'x' } })
    expect(describeApiError(error)).toMatch(message)
  })

  it('keeps the API message for other structured errors', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse({ code: 'VALIDATION_ERROR', message: 'Paramètres invalides.' }, 422))
    const error = await api.predict(pngFile(), 'road').catch((e: unknown) => e)
    expect(describeApiError(error)).toBe('Paramètres invalides. (HTTP 422)')
  })

  it('handles non-JSON error bodies', async () => {
    fetchMock.mockResolvedValueOnce(new Response('Bad gateway', { status: 502 }))
    const error = await api.health().catch((e: unknown) => e)
    expect(error).toMatchObject({ status: 502, message: 'Bad gateway', code: undefined })
  })

  it('reports an unreachable API (network or CORS failure)', async () => {
    fetchMock.mockRejectedValueOnce(new TypeError('Failed to fetch'))
    const error = await api.health().catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiUnreachableError)
    expect(describeApiError(error)).toMatch(/cannot reach the inference api at http:\/\/localhost:8000/i)
  })

  it('times out a request that never answers', async () => {
    vi.useFakeTimers()
    fetchMock.mockImplementationOnce(
      (_url, init) =>
        new Promise((_resolve, reject) => {
          init?.signal?.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')))
        }),
    )
    const pending = api.health().catch((e: unknown) => e)
    await vi.advanceTimersByTimeAsync(5_001)
    const error = await pending
    expect(error).toBeInstanceOf(ApiUnreachableError)
    expect((error as ApiUnreachableError).timedOut).toBe(true)
  })

  it('propagates a caller cancellation as AbortError', async () => {
    const controller = new AbortController()
    fetchMock.mockImplementationOnce(
      (_url, init) =>
        new Promise((_resolve, reject) => {
          init?.signal?.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')))
        }),
    )
    const pending = api.predict(pngFile(), 'road', controller.signal).catch((e: unknown) => e)
    controller.abort()
    expect(await pending).toMatchObject({ name: 'AbortError' })
  })
})

describe('normalizePrediction', () => {
  it('maps the API contract to normalized regions without inventing fields', () => {
    const r = normalizePrediction(PREDICTION, 420)
    expect(r).toMatchObject({
      task: 'road',
      imageWidth: 640,
      imageHeight: 480,
      inferenceMs: 310.5,
      serverMs: 402.25,
      clientMs: 420,
      modelVersion: 'R1-fp32-125c50ee',
      maskPng: 'data:image/png;base64,iVBORw0KGgo=',
    })
    expect(r.classStats).toBe(PREDICTION.class_stats)
    const pothole = r.detections[0]
    expect(pothole).toMatchObject({ label: 'pothole', classId: 2, confidence: 0.91, bbox: [64, 48, 192, 144], areaRatio: 0.04 })
    expect(pothole.box).toEqual({ x: 0.1, y: 0.1, w: 0.2, h: 0.2 })
    expect(pothole.mask?.[1]).toEqual({ x: 0.3, y: 0.1 })
    expect(pothole).not.toHaveProperty('severity')
  })

  it('has no annotated image for a plain /predict response', () => {
    const { annotated_image: _drop, ...plain } = PREDICTION
    void _drop
    expect(normalizePrediction(plain, 1).annotatedPng).toBeUndefined()
  })
})
