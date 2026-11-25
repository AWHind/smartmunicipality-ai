/**
 * Contract of the SmartMunicipality FastAPI backend (backend/app/schemas.py).
 * Field names mirror the API responses exactly; do not rename them here.
 */

export type DetectionTask = 'road' | 'waste'

/** Error body returned by every 4xx/5xx response of the API. */
export interface ApiErrorBody {
  code: string
  message: string
  detail?: Record<string, unknown> | null
}

export type ApiErrorCode =
  | 'TASK_NOT_SUPPORTED'
  | 'INVALID_IMAGE'
  | 'FILE_TOO_LARGE'
  | 'VALIDATION_ERROR'
  | 'MODEL_NOT_LOADED'

export interface HealthResponse {
  status: 'ok' | 'degraded'
  model_loaded: boolean
  gpu_available: boolean
  execution_provider?: string | null
  version: string
  model_version?: string | null
  uptime_seconds: number
  load_error?: string | null
  environment?: 'development' | 'test' | 'production' | null
  /** Authentication actually enforced by the API. */
  auth_mode?: 'supabase' | 'local' | null
  public_predict?: boolean | null
  persistence?: 'enabled' | 'disabled' | 'unavailable' | null
  schema_version?: number | null
  /** Features really available on this deployment. */
  features?: Record<string, boolean> | null
}

export type RGB = [number, number, number]

export interface ModelMetadata {
  name: string
  version: string
  framework: 'onnxruntime'
  task: 'road'
  segmentation: 'semantic'
  architecture?: string | null
  variant: string
  classes: string[]
  colors: Record<string, RGB>
  input_size: number
  metrics: Record<string, number>
  onnx_file: string
  onnx_sha256: string
  opset?: number | null
  mlflow_run_id?: string | null
  execution_provider?: string | null
}

/** Bounding box in source image pixels: [x1, y1, x2, y2] (x2, y2 exclusive). */
export type BBox = [number, number, number, number]

/** One segmented region (connected component of a non-background class). */
export interface RawDetection {
  class_id: number
  class_name: string
  confidence: number
  bbox: BBox
  /** Outer contour in image pixels: [[x, y], ...]. */
  mask: [number, number][]
  /** Share of the model grid covered by the region (0–1). */
  area_ratio: number
}

export interface ClassStat {
  class_id: number
  class_name: string
  pixel_count: number
  pixel_ratio: number
  mean_confidence: number
}

export interface EncodedMask {
  encoding: 'png_base64'
  width: number
  height: number
  /** Grayscale PNG, pixel value = class index. */
  data: string
  classes: string[]
}

export interface Timing {
  decode_ms: number
  preprocess_ms: number
  inference_ms: number
  postprocess_ms: number
  total_ms: number
}

export interface PredictResponse {
  task: 'road'
  detections: RawDetection[]
  image_width: number
  image_height: number
  inference_ms: number
  server_ms: number
  model_version: string
  class_stats: ClassStat[]
  mask: EncodedMask
  timing_ms: Timing
}

export interface PredictVisualizeResponse extends PredictResponse {
  /** Base64 PNG of the image with the predicted classes blended in (server-side). */
  annotated_image: string
}

/* ------------------------------------------------- persistent inspections (P1/P2) */
/* Mirrors backend/app/inspection_schemas.py. Every route requires a Supabase access token. */

export type InspectionStatus = 'new' | 'in_review' | 'confirmed' | 'false_positive' | 'assigned' | 'resolved'
/** Manual only: the model never outputs a severity. */
export type InspectionSeverity = 'low' | 'medium' | 'high' | 'critical'

export interface InspectionSummary {
  id: number
  task: 'road'
  status: InspectionStatus
  severity: InspectionSeverity | null
  severity_source: 'manual' | null
  region_count: number
  regions_by_class: Record<string, number>
  image_width: number
  image_height: number
  original_filename: string | null
  image_sha256: string
  model_version: string
  inference_ms: number
  created_at: string
  updated_at: string
  /** A real GPS position (photo EXIF, stored on request) exists for this inspection. */
  has_location: boolean
  /** Automatic suggestion (rule r1-heuristic-1) from the model outputs; never the validated severity. */
  suggested_severity?: InspectionSeverity | null
  /** Team currently assigned (schema v4 only). */
  assigned_team?: string | null
}

/** Explainable severity suggestion computed from the saved model outputs (not stored, not validated). */
export interface SeveritySuggestion {
  level: InspectionSeverity | null
  rule_version: string
  reasons: string[]
  factors: Record<string, number | null>
}

export interface CurrentAssignment {
  team_id: number
  team_name: string
  assigned_at: string
}

export interface InspectionLocation {
  latitude: number
  longitude: number
  source: 'exif'
  recorded_at: string
}

export interface InspectionRegion {
  id: number
  class_id: number
  class_name: string
  confidence: number
  bbox: BBox
  mask: [number, number][]
  area_ratio: number
  area_pixels: number | null
}

export interface InspectionHistoryEntry {
  field: 'status' | 'severity' | 'notes'
  old_value: string | null
  new_value: string | null
  comment: string | null
  changed_by: string | null
  changed_at: string
}

export interface InspectionDetail extends InspectionSummary {
  suggested_severity_detail?: SeveritySuggestion
  assignment?: CurrentAssignment | null
  location: InspectionLocation | null
  notes: string | null
  /** Owner: Supabase user id (sub) of the creator. */
  created_by: string | null
  params: Record<string, unknown>
  timing_ms: Timing
  server_ms: number
  image: { sha256: string; mime_type: string; size_bytes: number; width: number; height: number; original_filename: string | null }
  model: {
    version: string
    onnx_sha256: string
    model_id: string | null
    architecture: string | null
    variant: string | null
    opset: number | null
    val_miou_fg: number | null
    mlflow_run_id: string | null
  }
  class_stats: ClassStat[]
  regions: InspectionRegion[]
  history: InspectionHistoryEntry[]
  image_url: string
  mask_url: string
  mask_sha256: string
}

export interface InspectionCreated extends InspectionDetail {
  /** True when this user had already analysed this exact image with the same model. */
  deduplicated: boolean
  /** What happened to the photo GPS position requested with store_gps (never estimated). */
  gps_status: 'not_requested' | 'stored' | 'not_in_image' | 'storage_unavailable' | 'existing'
}

export interface InspectionPage {
  items: InspectionSummary[]
  total: number
  page: number
  page_size: number
}

export interface InspectionListQuery {
  page?: number
  page_size?: number
  status?: InspectionStatus
  severity?: InspectionSeverity
  class_name?: string
  has_regions?: boolean
  has_location?: boolean
  created_from?: string
  created_to?: string
  q?: string
  team_id?: number
  sort?: '-created_at' | 'created_at' | '-region_count' | 'region_count'
}

export interface InferenceStats {
  count: number
  mean: number
  median: number
  p95: number
  min: number
  max: number
}

/** GET /inspections/stats: computed on the caller's own inspections. */
export interface InspectionStats {
  total_inspections: number
  distinct_images: number
  inspections_with_regions: number
  regions_total: number
  regions_by_class: Record<string, number>
  inspections_by_class: Record<string, number>
  status_counts: Record<InspectionStatus, number>
  /** Manual severity; 'unset' = not assessed. */
  severity_counts: Record<InspectionSeverity | 'unset', number>
  /** Automatic suggestions; 'none' = nothing segmented. */
  suggested_severity_counts?: Record<InspectionSeverity | 'none', number>
  inference_ms: InferenceStats | null
  first_inspection_at: string | null
  last_inspection_at: string | null
  location_storage: boolean
  located_inspections: number | null
}

export type TrendBucket = 'day' | 'week' | 'month'

export interface TrendPoint {
  start: string
  end: string
  inspections: number
  regions: number
  regions_by_class: Record<string, number>
}

export interface InspectionTrends {
  bucket: TrendBucket
  timezone: 'UTC'
  points: TrendPoint[]
}

export interface LocationPoint {
  inspection_id: number
  latitude: number
  longitude: number
  source: 'exif'
  status: InspectionStatus
  severity: InspectionSeverity | null
  region_count: number
  regions_by_class: Record<string, number>
  original_filename: string | null
  created_at: string
}

export interface InspectionLocations {
  location_storage: boolean
  reason: string | null
  total_inspections: number
  located_inspections: number
  points: LocationPoint[]
}

/** Manual update. `severity: null` / `notes: null` clear the value. */
export interface InspectionUpdate {
  status?: InspectionStatus
  severity?: InspectionSeverity | null
  notes?: string | null
  comment?: string
}

/* ------------------------------------------------------------------ UI model */

/** Region normalized to 0–1 for resolution-independent rendering. */
export interface Detection {
  id: string
  classId: number
  label: string
  confidence: number
  box: { x: number; y: number; w: number; h: number }
  /** Pixel bbox as returned by the API. */
  bbox: BBox
  mask?: { x: number; y: number }[]
  areaRatio: number
}

export interface AnalysisResult {
  task: 'road'
  detections: Detection[]
  classStats: ClassStat[]
  imageWidth: number
  imageHeight: number
  modelVersion: string
  inferenceMs: number
  serverMs: number
  /** Round trip measured in the browser (upload + server + download). */
  clientMs: number
  timing: Timing
  /** data: URL of the class-index mask PNG (stateless /predict responses only). */
  maskPng?: string
  /** data: URL of the server-annotated PNG, when /predict/visualize was used. */
  annotatedPng?: string
  /** Persistent inspection (POST /inspections): its id; the mask is GET /inspections/{id}/mask. */
  inspectionId?: number
  /** True when the API returned this user's existing inspection for the same image. */
  deduplicated?: boolean
  createdAt?: string
  gpsStatus?: InspectionCreated['gps_status']
  location?: InspectionLocation | null
  /** Automatic, explainable severity suggestion (persisted inspections only). */
  suggestedSeverity?: SeveritySuggestion
}

/** Severity levels, always assessed manually by a reviewer: the model does not output a severity. */
export type Severity = 'low' | 'medium' | 'high' | 'critical'

/* ------------------------------------------------------- teams (schema v4, backend/app/teams.py) */

export interface Team {
  id: number
  name: string
  active: boolean
  open_assignments: number
  created_at: string
  updated_at: string
}

export interface TeamList {
  items: Team[]
}

export interface Assignment {
  id: number
  team_id: number
  team_name: string
  assigned_by: string
  assigned_at: string
  ended_at: string | null
  note: string | null
}

export interface AssignmentState {
  inspection_id: number
  status: InspectionStatus
  current: Assignment | null
  history: Assignment[]
}
