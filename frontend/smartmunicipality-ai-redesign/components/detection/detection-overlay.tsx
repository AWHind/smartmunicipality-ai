'use client'

import type { Detection } from '@/lib/api/types'
import { colorForLabel, labelForClass, type DetectionClass } from '@/lib/detection-classes'

/** Original image with the API regions drawn on top: bounding boxes and contours (SVG). */
export function DetectionOverlay({
  src,
  alt,
  detections,
  width,
  height,
  classes,
  showMasks,
  showBoxes = true,
  showLabels,
  highlightId,
  onHover,
}: {
  src: string
  alt: string
  detections: Detection[]
  width: number
  height: number
  classes?: DetectionClass[]
  showMasks: boolean
  showBoxes?: boolean
  showLabels: boolean
  highlightId?: string
  onHover?: (id?: string) => void
}) {
  return (
    <div className="relative w-full overflow-hidden rounded-lg bg-forest" style={{ aspectRatio: `${width} / ${height}` }}>
      {/* eslint-disable-next-line @next/next/no-img-element -- user uploads are blob: URLs */}
      <img src={src || '/placeholder.svg'} alt={alt} className="absolute inset-0 size-full object-cover" />
      <svg
        viewBox="0 0 1000 1000"
        preserveAspectRatio="none"
        className="absolute inset-0 size-full"
        role="img"
        aria-label={`${detections.length} segmented regions overlaid on image`}
      >
        {detections.map((d) => {
          const color = colorForLabel(d.label, classes)
          const dim = highlightId && highlightId !== d.id
          const { x, y, w, h } = d.box
          return (
            <g
              key={d.id}
              data-testid="overlay-region"
              opacity={dim ? 0.3 : 1}
              onMouseEnter={() => onHover?.(d.id)}
              onMouseLeave={() => onHover?.(undefined)}
              className="transition-opacity"
            >
              {showMasks && d.mask && d.mask.length >= 3 && (
                <polygon
                  points={d.mask.map((p) => `${p.x * 1000},${p.y * 1000}`).join(' ')}
                  fill={color}
                  fillOpacity={0.32}
                  stroke={color}
                  strokeWidth={1.5}
                  vectorEffect="non-scaling-stroke"
                />
              )}
              {showBoxes && (
                <rect
                  x={x * 1000}
                  y={y * 1000}
                  width={w * 1000}
                  height={h * 1000}
                  fill="transparent"
                  stroke={color}
                  strokeWidth={highlightId === d.id ? 3 : 2}
                  vectorEffect="non-scaling-stroke"
                />
              )}
            </g>
          )
        })}
      </svg>
      {showLabels &&
        detections.map((d) => {
          const dim = highlightId && highlightId !== d.id
          return (
            <span
              key={d.id}
              aria-hidden
              className="pointer-events-none absolute -translate-y-full whitespace-nowrap rounded-t-sm px-1.5 py-0.5 font-mono text-[10px] font-medium leading-tight text-forest transition-opacity md:text-[11px]"
              style={{
                left: `${d.box.x * 100}%`,
                top: `${d.box.y * 100}%`,
                backgroundColor: colorForLabel(d.label, classes),
                opacity: dim ? 0.3 : 1,
              }}
            >
              {labelForClass(d.label)} {(d.confidence * 100).toFixed(0)}%
            </span>
          )
        })}
    </div>
  )
}
