import type { ModelMetadata, RGB } from './api/types'

export interface DetectionClass {
  /** Class name exactly as returned by the API (`class_name`). */
  id: string
  label: string
  color: string
}

/**
 * Classes of the served road model (R1, Pothole Mix v2). Background is never listed as a region.
 * Colors match the model metadata palette (also used by the server-annotated image); when the
 * API is reachable, `roadClassesFrom(metadata)` takes the values from /model/metadata instead.
 */
export const ROAD_CLASSES: DetectionClass[] = [
  { id: 'crack', label: 'Crack', color: 'rgb(255, 200, 0)' },
  { id: 'pothole', label: 'Pothole', color: 'rgb(255, 0, 0)' },
]

const BACKGROUND = 'background'

function rgb([r, g, b]: RGB) {
  return `rgb(${r}, ${g}, ${b})`
}

function titleCase(name: string) {
  return name.replace(/[_-]+/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())
}

export function roadClassesFrom(metadata?: ModelMetadata | null): DetectionClass[] {
  if (!metadata?.classes?.length) return ROAD_CLASSES
  return metadata.classes
    .filter((name) => name !== BACKGROUND)
    .map((name) => ({
      id: name,
      label: titleCase(name),
      color: metadata.colors?.[name] ? rgb(metadata.colors[name]) : colorForLabel(name),
    }))
}

export function labelForClass(name: string): string {
  return ROAD_CLASSES.find((c) => c.id === name)?.label ?? titleCase(name)
}

export function colorForLabel(name: string, classes: DetectionClass[] = ROAD_CLASSES): string {
  return classes.find((c) => c.id === name)?.color ?? '#10B981'
}
