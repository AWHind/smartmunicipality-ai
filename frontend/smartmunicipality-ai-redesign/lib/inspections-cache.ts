import type { InspectionListQuery, InspectionSummary } from './api/types'

/**
 * SWR keys for persisted inspections: ['inspections', userId, ...query]. The user id is part of
 * the key, so a list cached for one Supabase user is never returned for another user. The id is
 * only used client-side: the API derives the owner from the verified access token.
 */
export const INSPECTIONS_CACHE_KEY = 'inspections'

/** List key: every filter is part of the key (and the user id always). */
export function inspectionsKey(userId: string | null, query: InspectionListQuery) {
  return userId ? ([INSPECTIONS_CACHE_KEY, userId, 'list', JSON.stringify(query)] as const) : null
}

function escapeCsv(value: string | number | null | undefined) {
  return `"${String(value ?? '').replaceAll('"', '""')}"`
}

/** CSV of persisted inspection summaries: only fields returned by GET /inspections. */
export function inspectionsToCsv(items: InspectionSummary[], classes: string[]): string {
  const header = [
    'id',
    'created_at',
    'original_filename',
    'image_width',
    'image_height',
    'region_count',
    ...classes.map((c) => `regions_${c}`),
    'status',
    'severity',
    'model_version',
    'inference_ms',
  ]
  const rows = items.map((i) => [
    i.id,
    i.created_at,
    i.original_filename,
    i.image_width,
    i.image_height,
    i.region_count,
    ...classes.map((c) => i.regions_by_class[c] ?? 0),
    i.status,
    i.severity,
    i.model_version,
    i.inference_ms.toFixed(1),
  ])
  return [header, ...rows].map((r) => r.map(escapeCsv).join(',')).join('\r\n')
}
