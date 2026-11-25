import type {
  HealthResponse,
  InspectionCreated,
  InspectionSummary,
  ModelMetadata,
  PredictVisualizeResponse,
} from '@/lib/api/types'

/** Response shapes copied from backend/app/schemas.py (values are test fixtures, not results). */
export const HEALTH_OK: HealthResponse = {
  status: 'ok',
  model_loaded: true,
  gpu_available: false,
  execution_provider: 'CPUExecutionProvider',
  version: '1.0.0',
  model_version: 'R1-fp32-125c50ee',
  uptime_seconds: 12.5,
  load_error: null,
}

export const HEALTH_DEGRADED: HealthResponse = {
  ...HEALTH_OK,
  status: 'degraded',
  model_loaded: false,
  model_version: null,
  load_error: 'modèle absent : /app/models/onnx/R1_unet_resnet34_shapefix.onnx',
}

export const METADATA: ModelMetadata = {
  name: 'smartmunicipality-roads',
  version: 'R1-fp32-125c50ee',
  framework: 'onnxruntime',
  task: 'road',
  segmentation: 'semantic',
  architecture: 'unet+resnet34',
  variant: 'fp32',
  classes: ['background', 'crack', 'pothole'],
  colors: { background: [0, 0, 0], crack: [255, 200, 0], pothole: [255, 0, 0] },
  input_size: 512,
  metrics: { val_miou_fg: 0.5412031203576317 },
  onnx_file: 'R1_unet_resnet34_shapefix.onnx',
  onnx_sha256: '125c50eeb2cf9bc528a2d4f633f32077ce0c62e093db96321fabc431a5561de7',
  opset: 17,
  mlflow_run_id: '69a484f53cef4da881c2afa05abd6568',
  execution_provider: 'CPUExecutionProvider',
}

export const PREDICTION: PredictVisualizeResponse = {
  task: 'road',
  image_width: 640,
  image_height: 480,
  inference_ms: 310.5,
  server_ms: 402.25,
  model_version: 'R1-fp32-125c50ee',
  detections: [
    {
      class_id: 2,
      class_name: 'pothole',
      confidence: 0.91,
      bbox: [64, 48, 192, 144],
      mask: [
        [64, 48],
        [192, 48],
        [192, 144],
        [64, 144],
      ],
      area_ratio: 0.04,
    },
    {
      class_id: 1,
      class_name: 'crack',
      confidence: 0.62,
      bbox: [320, 240, 480, 260],
      mask: [
        [320, 240],
        [480, 240],
        [480, 260],
      ],
      area_ratio: 0.01,
    },
  ],
  class_stats: [
    { class_id: 0, class_name: 'background', pixel_count: 290000, pixel_ratio: 0.944, mean_confidence: 0.99 },
    { class_id: 1, class_name: 'crack', pixel_count: 3200, pixel_ratio: 0.0104, mean_confidence: 0.62 },
    { class_id: 2, class_name: 'pothole', pixel_count: 14000, pixel_ratio: 0.0456, mean_confidence: 0.91 },
  ],
  mask: { encoding: 'png_base64', width: 640, height: 480, data: 'iVBORw0KGgo=', classes: ['background', 'crack', 'pothole'] },
  timing_ms: { decode_ms: 20, preprocess_ms: 10, inference_ms: 310.5, postprocess_ms: 61.75, total_ms: 402.25 },
  annotated_image: 'iVBORw0KGgoANNOTATED',
}

export function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
}

export function pngFile(name = 'road.png', bytes = 2048, type = 'image/png') {
  return new File([new Uint8Array(bytes)], name, { type })
}

/** POST /inspections response (backend/app/inspection_schemas.py: InspectionCreated). */
export const INSPECTION_CREATED: InspectionCreated = {
  id: 12,
  task: 'road',
  status: 'new',
  severity: null,
  severity_source: null,
  region_count: 2,
  regions_by_class: { pothole: 1, crack: 1 },
  image_width: 640,
  image_height: 480,
  original_filename: 'road.png',
  image_sha256: 'a'.repeat(64),
  model_version: 'R1-fp32-125c50ee',
  inference_ms: 310.5,
  created_at: '2026-11-25T14:00:00Z',
  updated_at: '2026-11-25T14:00:00Z',
  notes: null,
  created_by: 'user-A',
  params: { min_region_pixels: 16, max_regions_per_class: 100, polygon_epsilon: 1, input_size: 512 },
  timing_ms: PREDICTION.timing_ms,
  server_ms: 402.25,
  image: { sha256: 'a'.repeat(64), mime_type: 'image/png', size_bytes: 2048, width: 640, height: 480, original_filename: 'road.png' },
  model: {
    version: 'R1-fp32-125c50ee',
    onnx_sha256: '125c50eeb2cf9bc528a2d4f633f32077ce0c62e093db96321fabc431a5561de7',
    model_id: 'R1',
    architecture: 'unet+resnet34',
    variant: 'fp32',
    opset: 17,
    val_miou_fg: 0.5412,
    mlflow_run_id: '69a484f53cef4da881c2afa05abd6568',
  },
  class_stats: PREDICTION.class_stats,
  regions: PREDICTION.detections.map((d, i) => ({ ...d, id: 100 + i, area_pixels: 1000 + i })),
  history: [],
  image_url: '/inspections/12/image',
  mask_url: '/inspections/12/mask',
  mask_sha256: 'b'.repeat(64),
  has_location: false,
  location: null,
  deduplicated: false,
  gps_status: 'not_requested',
}

export function summaryOf(id: number, overrides: Partial<InspectionSummary> = {}): InspectionSummary {
  return {
    id,
    task: 'road',
    status: 'new',
    severity: null,
    severity_source: null,
    region_count: 3,
    regions_by_class: { crack: 2, pothole: 1 },
    image_width: 1300,
    image_height: 1300,
    original_filename: `img-${id}.jpg`,
    image_sha256: String(id).padStart(64, '0'),
    model_version: 'R1-fp32-125c50ee',
    inference_ms: 300 + id,
    created_at: '2026-11-25T14:00:00Z',
    updated_at: '2026-11-25T14:00:00Z',
    has_location: false,
    ...overrides,
  }
}
