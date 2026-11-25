import { getAccessToken, refreshAccessToken } from './auth-token'
import type {
  AnalysisResult,
  ApiErrorBody,
  DetectionTask,
  HealthResponse,
  InspectionCreated,
  InspectionDetail,
  InspectionListQuery,
  InspectionLocations,
  InspectionPage,
  InspectionStats,
  InspectionTrends,
  TrendBucket,
  InspectionUpdate,
  AssignmentState,
  ModelMetadata,
  PredictResponse,
  PredictVisualizeResponse,
  RawDetection,
  Team,
  TeamList,
} from './types'

/**
 * Single service layer for the SmartMunicipality FastAPI backend (backend/app/main.py).
 *
 * The base URL comes from NEXT_PUBLIC_API_BASE_URL (e.g. http://localhost:8000). Next.js inlines
 * NEXT_PUBLIC_* variables at build time, so the value must be set before `next build`.
 * The browser calls the API directly: the API must allow the frontend origin (CORS_ORIGINS,
 * default http://localhost:3000).
 */
export function getApiBaseUrl(): string {
  return (process.env.NEXT_PUBLIC_API_BASE_URL ?? '').trim().replace(/\/+$/, '')
}

export function isApiConfigured(): boolean {
  return getApiBaseUrl().length > 0
}

export const PREDICT_TIMEOUT_MS = 120_000

export class ApiNotConfiguredError extends Error {
  constructor() {
    super('The inference API is not configured. Set NEXT_PUBLIC_API_BASE_URL (e.g. http://localhost:8000).')
    this.name = 'ApiNotConfiguredError'
  }
}

/** HTTP error from the API, carrying its structured body ({code, message, detail}) when present. */
export class ApiError extends Error {
  readonly status: number
  readonly code?: string
  readonly detail?: Record<string, unknown> | null

  constructor(message: string, status: number, code?: string, detail?: Record<string, unknown> | null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.detail = detail
  }
}

/** Network failure, timeout or CORS rejection: the API could not be reached. */
export class ApiUnreachableError extends Error {
  readonly timedOut: boolean
  constructor(message: string, timedOut = false) {
    super(message)
    this.name = 'ApiUnreachableError'
    this.timedOut = timedOut
  }
}

function isErrorBody(value: unknown): value is ApiErrorBody {
  return (
    typeof value === 'object' &&
    value !== null &&
    typeof (value as ApiErrorBody).code === 'string' &&
    typeof (value as ApiErrorBody).message === 'string'
  )
}

async function toApiError(res: Response): Promise<ApiError> {
  const text = await res.text().catch(() => '')
  try {
    const body: unknown = JSON.parse(text)
    if (isErrorBody(body)) return new ApiError(body.message, res.status, body.code, body.detail ?? null)
  } catch {
    /* not JSON */
  }
  return new ApiError(text || `Request failed with status ${res.status}`, res.status)
}

type RequestOptions = RequestInit & {
  timeoutMs?: number
  /** Send the Supabase access token (protected routes). */
  auth?: boolean
}

async function send(base: string, path: string, init: RequestInit, timeoutMs: number, signal?: AbortSignal | null) {
  const controller = new AbortController()
  let timedOut = false
  const timer = setTimeout(() => {
    timedOut = true
    controller.abort()
  }, timeoutMs)
  const onAbort = () => controller.abort()
  signal?.addEventListener('abort', onAbort, { once: true })
  try {
    return await fetch(`${base}${path}`, { ...init, signal: controller.signal })
  } catch {
    if (signal?.aborted) throw new DOMException('Request cancelled', 'AbortError')
    if (timedOut) throw new ApiUnreachableError(`The API did not answer within ${Math.round(timeoutMs / 1000)} s.`, true)
    throw new ApiUnreachableError(
      `Cannot reach the inference API at ${base}. Check that the backend is running and allows this origin (CORS).`,
    )
  } finally {
    clearTimeout(timer)
    signal?.removeEventListener('abort', onAbort)
  }
}

function withToken(init: RequestInit, token: string | null): RequestInit {
  if (!token) return init
  const headers = new Headers(init.headers)
  headers.set('Authorization', `Bearer ${token}`)
  return { ...init, headers }
}

/**
 * Sends a request and returns the successful Response. With `auth`, the Supabase access token is
 * attached; on 401 the session is refreshed once and the request retried with the new token.
 * A remaining 401 is thrown as ApiError (code UNAUTHORIZED).
 */
async function fetchApi(path: string, { timeoutMs = 30_000, signal, auth = false, ...init }: RequestOptions = {}) {
  const base = getApiBaseUrl()
  if (!base) throw new ApiNotConfiguredError()

  const token = auth ? await getAccessToken() : null
  signal?.throwIfAborted() // cancelled while the session token was being read
  let res = await send(base, path, withToken(init, token), timeoutMs, signal)
  if (res.status === 401 && auth) {
    const refreshed = await refreshAccessToken()
    if (refreshed && refreshed !== token) {
      res = await send(base, path, withToken(init, refreshed), timeoutMs, signal)
    }
  }
  if (!res.ok) throw await toApiError(res)
  return res
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  return (await (await fetchApi(path, options)).json()) as T
}

function imageForm(file: File, task: DetectionTask) {
  const body = new FormData()
  body.append('file', file)
  body.append('task', task)
  return body
}

function queryString(query: InspectionListQuery | Record<string, string | number | boolean | undefined> = {}) {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== null && value !== '') params.set(key, String(value))
  }
  const qs = params.toString()
  return qs ? `?${qs}` : ''
}

/**
 * Persistent inspections (backend P1/P2). Every call is authenticated with the Supabase access
 * token; the backend only ever returns the caller's own inspections (others answer 404).
 */
export const inspectionsApi = {
  /** `storeGps`: save the photo's EXIF GPS position if it has one (explicit user choice). */
  create: (file: File, signal?: AbortSignal, options: { storeGps?: boolean } = {}) => {
    const body = imageForm(file, 'road')
    body.append('store_gps', options.storeGps ? 'true' : 'false')
    return request<InspectionCreated>('/inspections', {
      method: 'POST',
      body,
      timeoutMs: PREDICT_TIMEOUT_MS,
      signal,
      auth: true,
    })
  },
  stats: (signal?: AbortSignal) => request<InspectionStats>('/inspections/stats', { signal, auth: true }),
  trends: (bucket: TrendBucket, periods: number, signal?: AbortSignal) =>
    request<InspectionTrends>(`/inspections/trends${queryString({ bucket, periods })}`, {
      signal,
      auth: true,
    }),
  locations: (limit = 500, signal?: AbortSignal) =>
    request<InspectionLocations>(`/inspections/locations?limit=${limit}`, { signal, auth: true }),
  list: (query?: InspectionListQuery, signal?: AbortSignal) =>
    request<InspectionPage>(`/inspections${queryString(query)}`, { signal, auth: true }),
  get: (id: number, signal?: AbortSignal) =>
    request<InspectionDetail>(`/inspections/${id}`, { signal, auth: true }),
  update: (id: number, update: InspectionUpdate, signal?: AbortSignal) =>
    request<InspectionDetail>(`/inspections/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(update),
      signal,
      auth: true,
    }),
  /** Original image as a Blob (an <img src> cannot carry the Authorization header). */
  image: async (id: number, signal?: AbortSignal) =>
    (await fetchApi(`/inspections/${id}/image`, { signal, auth: true })).blob(),
  /** Class-index mask PNG as a Blob. */
  mask: async (id: number, signal?: AbortSignal) =>
    (await fetchApi(`/inspections/${id}/mask`, { signal, auth: true })).blob(),
  /** Annotated PNG rendered by the API from the stored image + stored mask (no new inference). */
  annotated: async (id: number, signal?: AbortSignal) =>
    (await fetchApi(`/inspections/${id}/annotated`, { signal, auth: true })).blob(),
}

const JSON_HEADERS = { 'Content-Type': 'application/json' }

/** Intervention teams and assignments (backend schema v4; 503 TEAMS_UNAVAILABLE before migration 4). */
export const teamsApi = {
  list: (includeInactive = false, signal?: AbortSignal) =>
    request<TeamList>(`/teams${includeInactive ? '?include_inactive=true' : ''}`, { signal, auth: true }),
  create: (name: string) =>
    request<Team>('/teams', { method: 'POST', headers: JSON_HEADERS, body: JSON.stringify({ name }), auth: true }),
  update: (id: number, update: { name?: string; active?: boolean }) =>
    request<Team>(`/teams/${id}`, { method: 'PATCH', headers: JSON_HEADERS, body: JSON.stringify(update), auth: true }),
  assignments: (inspectionId: number, signal?: AbortSignal) =>
    request<AssignmentState>(`/inspections/${inspectionId}/assignments`, { signal, auth: true }),
  /** `teamId: null` ends the current assignment (history is kept). */
  assign: (inspectionId: number, teamId: number | null, note?: string) =>
    request<AssignmentState>(`/inspections/${inspectionId}/assignment`, {
      method: 'PUT',
      headers: JSON_HEADERS,
      body: JSON.stringify(note ? { team_id: teamId, note } : { team_id: teamId }),
      auth: true,
    }),
}

export const api = {
  health: (signal?: AbortSignal) => request<HealthResponse>('/health', { timeoutMs: 5_000, signal }),
  modelMetadata: (signal?: AbortSignal) => request<ModelMetadata>('/model/metadata', { signal }),
  predict: (file: File, task: DetectionTask, signal?: AbortSignal) =>
    request<PredictResponse>('/predict', {
      method: 'POST',
      body: imageForm(file, task),
      timeoutMs: PREDICT_TIMEOUT_MS,
      signal,
      auth: true, // required by the API in production (PUBLIC_PREDICT=false)
    }),
  /** Same prediction plus the server-annotated image (base64), as JSON. */
  predictVisualize: (file: File, task: DetectionTask, signal?: AbortSignal) =>
    request<PredictVisualizeResponse>('/predict/visualize?response_format=json', {
      method: 'POST',
      body: imageForm(file, task),
      timeoutMs: PREDICT_TIMEOUT_MS,
      signal,
      auth: true,
    }),
}

/** User-facing message for any error raised by the client. */
export function describeApiError(error: unknown): string {
  if (error instanceof ApiError) {
    switch (error.code) {
      case 'INVALID_IMAGE':
        return 'The API could not read this file as an image. Try a valid JPG, PNG or WebP.'
      case 'FILE_TOO_LARGE':
        return 'The image exceeds the API upload limit.'
      case 'MODEL_NOT_LOADED':
        return 'The API is running but the segmentation model is not loaded. Check the backend logs.'
      case 'TASK_NOT_SUPPORTED':
        return 'This task is not supported by the current API (only road segmentation is served).'
      case 'UNAUTHORIZED':
        return 'Your session has expired or is not valid. Please sign in again.'
      case 'INSPECTION_NOT_FOUND':
        return 'This inspection does not exist or is not yours.'
      case 'PERSISTENCE_DISABLED':
        return 'Saving inspections is not enabled on the API (DATABASE_URL and STORAGE_DIR are not set). Nothing was saved.'
      case 'PERSISTENCE_UNAVAILABLE':
        return 'The inspection database is unavailable (it may need a migration). Nothing was saved.'
      case 'AUTH_NOT_CONFIGURED':
      case 'AUTH_UNAVAILABLE':
        return 'The API cannot verify sign-ins right now. Check the backend authentication settings.'
      default:
        return `${error.message} (HTTP ${error.status})`
    }
  }
  if (error instanceof Error) return error.message
  return 'The request failed.'
}

export function normalizePrediction(
  res: PredictResponse | PredictVisualizeResponse,
  clientMs: number,
): AnalysisResult {
  const { image_width: w, image_height: h } = res
  return {
    task: res.task,
    imageWidth: w,
    imageHeight: h,
    modelVersion: res.model_version,
    inferenceMs: res.inference_ms,
    serverMs: res.server_ms,
    clientMs,
    timing: res.timing_ms,
    classStats: res.class_stats,
    maskPng: `data:image/png;base64,${res.mask.data}`,
    annotatedPng:
      'annotated_image' in res && res.annotated_image ? `data:image/png;base64,${res.annotated_image}` : undefined,
    detections: res.detections.map((d: RawDetection, i) => {
      const [x1, y1, x2, y2] = d.bbox
      return {
        id: `det-${i}`,
        classId: d.class_id,
        label: d.class_name,
        confidence: d.confidence,
        bbox: d.bbox,
        box: { x: x1 / w, y: y1 / h, w: (x2 - x1) / w, h: (y2 - y1) / h },
        mask: d.mask?.map(([x, y]) => ({ x: x / w, y: y / h })),
        areaRatio: d.area_ratio,
      }
    }),
  }
}

/**
 * Maps a persisted inspection (POST /inspections) to the UI model. Only fields present in the
 * response are used: regions, class statistics, timings, dimensions, model version, severity
 * suggestion. The response carries no mask pixels nor server-annotated image: they are fetched
 * separately with `inspectionsApi.mask(id)` / `inspectionsApi.annotated(id)` (stored files, no new inference).
 */
export function normalizeInspection(ins: InspectionCreated, clientMs: number): AnalysisResult {
  const { image_width: w, image_height: h } = ins
  return {
    task: ins.task,
    inspectionId: ins.id,
    deduplicated: ins.deduplicated,
    createdAt: ins.created_at,
    gpsStatus: ins.gps_status,
    location: ins.location,
    suggestedSeverity: ins.suggested_severity_detail,
    imageWidth: w,
    imageHeight: h,
    modelVersion: ins.model_version,
    inferenceMs: ins.timing_ms.inference_ms,
    serverMs: ins.server_ms,
    clientMs,
    timing: ins.timing_ms,
    classStats: ins.class_stats,
    detections: ins.regions.map((r, i) => {
      const [x1, y1, x2, y2] = r.bbox
      return {
        id: `det-${r.id ?? i}`,
        classId: r.class_id,
        label: r.class_name,
        confidence: r.confidence,
        bbox: r.bbox,
        box: { x: x1 / w, y: y1 / h, w: (x2 - x1) / w, h: (y2 - y1) / h },
        mask: r.mask?.map(([x, y]) => ({ x: x / w, y: y / h })),
        areaRatio: r.area_ratio,
      }
    }),
  }
}

/**
 * Persistent road analysis: ONE request, POST /inspections (inference + storage, authenticated).
 * No fallback to the stateless endpoint: if saving fails, the error is raised.
 */
export async function analyzeAndSaveRoadImage(
  file: File,
  signal?: AbortSignal,
  options: { storeGps?: boolean } = {},
): Promise<AnalysisResult> {
  const t0 = performance.now()
  const created = await inspectionsApi.create(file, signal, options)
  return normalizeInspection(created, performance.now() - t0)
}

/** Stateless road segmentation (POST /predict/visualize, nothing saved); measures the round trip. */
export async function analyzeRoadImage(file: File, signal?: AbortSignal): Promise<AnalysisResult> {
  const t0 = performance.now()
  const res = await api.predictVisualize(file, 'road', signal)
  return normalizePrediction(res, performance.now() - t0)
}
