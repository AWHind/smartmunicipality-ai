// @vitest-environment node
/**
 * Integration with the REAL FastAPI backend (no mock). Skipped unless INTEGRATION_API_URL is set.
 *
 *   INTEGRATION_API_URL=http://localhost:8000
 *   INTEGRATION_IMAGES=<image paths separated by ";">   (VALIDATION split images only)
 *
 * Uses the same client code as the browser (lib/api/client.ts).
 */
import { readFileSync } from 'node:fs'
import { basename } from 'node:path'
import { beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, analyzeRoadImage, api, describeApiError } from '@/lib/api/client'
import { roadClassesFrom } from '@/lib/detection-classes'
import { summarize } from '@/lib/history'

const API = process.env.INTEGRATION_API_URL
const IMAGES = (process.env.INTEGRATION_IMAGES ?? '').split(';').filter(Boolean)

function imageFile(path: string) {
  const type = /\.png$/i.test(path) ? 'image/png' : 'image/jpeg'
  return new File([readFileSync(path)], basename(path), { type })
}

describe.skipIf(!API)('real API integration', () => {
  beforeEach(() => {
    vi.stubEnv('NEXT_PUBLIC_API_BASE_URL', API ?? '')
  })

  beforeAll(() => {
    expect(IMAGES.length).toBeGreaterThan(0)
    expect(IMAGES.every((p) => p.replaceAll('\\', '/').includes('/data/validation/'))).toBe(true)
  })

  it('health and model metadata match the served model', async () => {
    const health = await api.health()
    expect(health).toMatchObject({ status: 'ok', model_loaded: true })
    const meta = await api.modelMetadata()
    expect(meta.classes).toEqual(['background', 'crack', 'pothole'])
    expect(roadClassesFrom(meta).map((c) => c.id)).toEqual(['crack', 'pothole'])
  })

  it('segments every validation image and maps the response consistently', async () => {
    const rows = []
    for (const path of IMAGES) {
      const result = await analyzeRoadImage(imageFile(path))
      expect(result.task).toBe('road')
      expect((result.maskPng ?? '').startsWith('data:image/png;base64,')).toBe(true)
      expect(result.annotatedPng?.startsWith('data:image/png;base64,')).toBe(true)
      expect(result.classStats.reduce((s, c) => s + c.pixel_ratio, 0)).toBeCloseTo(1, 6)
      for (const d of result.detections) {
        expect(['crack', 'pothole']).toContain(d.label)
        expect(d.box.x).toBeGreaterThanOrEqual(0)
        expect(d.box.x + d.box.w).toBeLessThanOrEqual(1 + 1e-9)
        expect(d.box.y + d.box.h).toBeLessThanOrEqual(1 + 1e-9)
        expect(d.confidence).toBeGreaterThan(0)
        expect(d.confidence).toBeLessThanOrEqual(1)
      }
      const entry = summarize(result, { name: basename(path), size: 0 })
      rows.push({
        image: path.replaceAll('\\', '/').split('/data/')[1],
        size: `${result.imageWidth}x${result.imageHeight}`,
        regions: entry.regionCount,
        crack: entry.regionsByClass.crack ?? 0,
        pothole: entry.regionsByClass.pothole ?? 0,
        inference_ms: Math.round(result.inferenceMs),
        server_ms: Math.round(result.serverMs),
        client_ms: Math.round(result.clientMs),
      })
    }
    console.table(rows)
  }, 600_000)

  it('waste is refused by the API with TASK_NOT_SUPPORTED', async () => {
    const error = await api.predict(imageFile(IMAGES[0]), 'waste').catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ status: 400, code: 'TASK_NOT_SUPPORTED' })
    expect(describeApiError(error)).toMatch(/only road segmentation/i)
  })

  it('an invalid file is refused with INVALID_IMAGE', async () => {
    const bogus = new File([new TextEncoder().encode('not an image')], 'fake.png', { type: 'image/png' })
    const error = await api.predict(bogus, 'road').catch((e: unknown) => e)
    expect(error).toMatchObject({ status: 400, code: 'INVALID_IMAGE' })
  })
})
