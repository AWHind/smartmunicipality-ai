import { describe, expect, it, vi } from 'vitest'
import { normalizePrediction } from '@/lib/api/client'
import { ROAD_CLASSES, colorForLabel, labelForClass, roadClassesFrom } from '@/lib/detection-classes'
import {
  HISTORY_KEY,
  HISTORY_LIMIT,
  addHistoryEntry,
  clearHistory,
  historyToCsv,
  readHistory,
  resetHistoryCache,
  summarize,
} from '@/lib/history'
import { maxUploadBytes, validateImageFile } from '@/lib/image-validation'
import { METADATA, PREDICTION } from './fixtures'

describe('validateImageFile', () => {
  it('accepts JPG, PNG and WebP within the limit', () => {
    for (const type of ['image/jpeg', 'image/png', 'image/webp']) {
      expect(validateImageFile({ name: 'a', size: 10, type })).toEqual({ ok: true })
    }
  })

  it('accepts a known extension when the browser gives no MIME type', () => {
    expect(validateImageFile({ name: 'ROAD.JPG', size: 10, type: '' })).toEqual({ ok: true })
  })

  it.each([
    [{ name: 'a.gif', size: 10, type: 'image/gif' }, /unsupported file type/i],
    [{ name: 'a.pdf', size: 10, type: 'application/pdf' }, /unsupported file type/i],
    [{ name: 'a.png', size: 0, type: 'image/png' }, /empty/i],
    [{ name: 'a.png', size: 15 * 1024 * 1024 + 1, type: 'image/png' }, /larger than 15 MB/i],
  ])('rejects %o', (file, reason) => {
    const res = validateImageFile(file)
    expect(res.ok).toBe(false)
    expect(!res.ok && res.reason).toMatch(reason)
  })

  it('follows NEXT_PUBLIC_MAX_UPLOAD_MB and falls back to 15 MB on invalid values', () => {
    vi.stubEnv('NEXT_PUBLIC_MAX_UPLOAD_MB', '2')
    expect(maxUploadBytes()).toBe(2 * 1024 * 1024)
    vi.stubEnv('NEXT_PUBLIC_MAX_UPLOAD_MB', 'abc')
    expect(maxUploadBytes()).toBe(15 * 1024 * 1024)
  })
})

describe('detection classes', () => {
  it('match the classes served by the model (background excluded)', () => {
    expect(ROAD_CLASSES.map((c) => c.id)).toEqual(['crack', 'pothole'])
    expect(roadClassesFrom(METADATA)).toEqual([
      { id: 'crack', label: 'Crack', color: 'rgb(255, 200, 0)' },
      { id: 'pothole', label: 'Pothole', color: 'rgb(255, 0, 0)' },
    ])
  })

  it('fall back to the built-in list without metadata', () => {
    expect(roadClassesFrom(undefined)).toBe(ROAD_CLASSES)
    expect(labelForClass('pothole')).toBe('Pothole')
    expect(labelForClass('new_class')).toBe('New Class')
    expect(colorForLabel('unknown')).toBe('#10B981')
  })
})

describe('analysis history', () => {
  const result = normalizePrediction(PREDICTION, 450)

  it('summarizes a real API result', () => {
    const e = summarize(result, { name: 'road.png', size: 2048 }, new Date('2026-11-25T10:00:00Z'))
    expect(e).toMatchObject({
      analyzedAt: '2026-11-25T10:00:00.000Z',
      fileName: 'road.png',
      regionCount: 2,
      regionsByClass: { pothole: 1, crack: 1 },
      pixelRatioByClass: { crack: 0.0104, pothole: 0.0456 },
      inferenceMs: 310.5,
      clientMs: 450,
      modelVersion: 'R1-fp32-125c50ee',
    })
    expect(e.meanConfidence).toBeCloseTo((0.91 + 0.62) / 2)
  })

  it('persists entries in localStorage, newest first, capped and clearable', () => {
    for (let i = 0; i < HISTORY_LIMIT + 3; i++) addHistoryEntry(summarize(result, { name: `f${i}.png`, size: 1 }))
    resetHistoryCache()
    const stored = readHistory()
    expect(stored).toHaveLength(HISTORY_LIMIT)
    expect(stored[0].fileName).toBe(`f${HISTORY_LIMIT + 2}.png`)
    clearHistory()
    expect(JSON.parse(window.localStorage.getItem(HISTORY_KEY) ?? 'null')).toEqual([])
  })

  it('ignores corrupted storage', () => {
    window.localStorage.setItem(HISTORY_KEY, '{not json')
    resetHistoryCache()
    expect(readHistory()).toEqual([])
  })

  it('exports CSV with one column per class', () => {
    const csv = historyToCsv([summarize(result, { name: 'a "b".png', size: 1 }, new Date(0))], ['crack', 'pothole'])
    const [header, row] = csv.split('\r\n')
    expect(header).toContain('"regions_crack","regions_pothole","pixel_ratio_crack","pixel_ratio_pothole"')
    expect(row).toContain('"a ""b"".png"')
    expect(row).toContain('"0.045600"')
  })
})
