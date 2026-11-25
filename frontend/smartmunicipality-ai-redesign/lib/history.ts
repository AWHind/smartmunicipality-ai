'use client'

import { useSyncExternalStore } from 'react'
import type { AnalysisResult } from './api/types'

/**
 * Real analysis history, kept in this browser only (localStorage). Each entry summarises one
 * actual API response; images and masks are not stored (size, privacy). Nothing is synthetic.
 */

export interface HistoryEntry {
  id: string
  analyzedAt: string
  fileName: string
  fileBytes: number
  imageWidth: number
  imageHeight: number
  modelVersion: string
  regionCount: number
  regionsByClass: Record<string, number>
  /** Share of image pixels per class (0–1), from class_stats. */
  pixelRatioByClass: Record<string, number>
  meanConfidence: number | null
  inferenceMs: number
  serverMs: number
  clientMs: number
}

export const HISTORY_KEY = 'smartmunicipality.analysis-history.v1'
export const HISTORY_LIMIT = 200

const listeners = new Set<() => void>()
let cache: HistoryEntry[] | null = null
const EMPTY: HistoryEntry[] = []

function storage(): Storage | null {
  try {
    return typeof window === 'undefined' ? null : window.localStorage
  } catch {
    return null
  }
}

export function readHistory(): HistoryEntry[] {
  if (cache) return cache
  const raw = storage()?.getItem(HISTORY_KEY)
  try {
    const parsed: unknown = raw ? JSON.parse(raw) : []
    cache = Array.isArray(parsed) ? (parsed as HistoryEntry[]) : []
  } catch {
    cache = []
  }
  return cache
}

function write(entries: HistoryEntry[]) {
  cache = entries
  try {
    storage()?.setItem(HISTORY_KEY, JSON.stringify(entries))
  } catch {
    /* quota or private mode: keep the in-memory copy */
  }
  listeners.forEach((l) => l())
}

export function summarize(result: AnalysisResult, file: { name: string; size: number }, now = new Date()): HistoryEntry {
  const regionsByClass: Record<string, number> = {}
  for (const d of result.detections) regionsByClass[d.label] = (regionsByClass[d.label] ?? 0) + 1
  const pixelRatioByClass: Record<string, number> = {}
  for (const s of result.classStats) if (s.class_name !== 'background') pixelRatioByClass[s.class_name] = s.pixel_ratio
  const meanConfidence = result.detections.length
    ? result.detections.reduce((sum, d) => sum + d.confidence, 0) / result.detections.length
    : null
  return {
    id: `${now.getTime().toString(36)}-${Math.random().toString(36).slice(2, 8)}`,
    analyzedAt: now.toISOString(),
    fileName: file.name,
    fileBytes: file.size,
    imageWidth: result.imageWidth,
    imageHeight: result.imageHeight,
    modelVersion: result.modelVersion,
    regionCount: result.detections.length,
    regionsByClass,
    pixelRatioByClass,
    meanConfidence,
    inferenceMs: result.inferenceMs,
    serverMs: result.serverMs,
    clientMs: result.clientMs,
  }
}

export function addHistoryEntry(entry: HistoryEntry) {
  write([entry, ...readHistory()].slice(0, HISTORY_LIMIT))
}

export function clearHistory() {
  write([])
}

function subscribe(listener: () => void) {
  listeners.add(listener)
  const onStorage = (e: StorageEvent) => {
    if (e.key === HISTORY_KEY) {
      cache = null
      listener()
    }
  }
  window.addEventListener('storage', onStorage)
  return () => {
    listeners.delete(listener)
    window.removeEventListener('storage', onStorage)
  }
}

export function useHistory(): HistoryEntry[] {
  return useSyncExternalStore(subscribe, readHistory, () => EMPTY)
}

/** Test helper: forget the in-memory cache. */
export function resetHistoryCache() {
  cache = null
}

function escapeCsv(value: string | number | null) {
  return `"${String(value ?? '').replaceAll('"', '""')}"`
}

export function historyToCsv(entries: HistoryEntry[], classes: string[]): string {
  const header = [
    'analyzed_at',
    'file_name',
    'image_width',
    'image_height',
    'model_version',
    'region_count',
    ...classes.map((c) => `regions_${c}`),
    ...classes.map((c) => `pixel_ratio_${c}`),
    'mean_region_confidence',
    'inference_ms',
    'server_ms',
    'client_ms',
  ]
  const rows = entries.map((e) => [
    e.analyzedAt,
    e.fileName,
    e.imageWidth,
    e.imageHeight,
    e.modelVersion,
    e.regionCount,
    ...classes.map((c) => e.regionsByClass[c] ?? 0),
    ...classes.map((c) => (e.pixelRatioByClass[c] ?? 0).toFixed(6)),
    e.meanConfidence === null ? '' : e.meanConfidence.toFixed(4),
    e.inferenceMs.toFixed(1),
    e.serverMs.toFixed(1),
    e.clientMs.toFixed(1),
  ])
  return [header, ...rows].map((r) => r.map(escapeCsv).join(',')).join('\r\n')
}
