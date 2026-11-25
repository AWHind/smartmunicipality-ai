'use client'

import 'leaflet/dist/leaflet.css'
import { useEffect } from 'react'
import { CircleMarker, MapContainer, Popup, TileLayer, useMap } from 'react-leaflet'
import type { InspectionStatus, LocationPoint } from '@/lib/api/types'

/** Marker colour by manual review status (the model outputs no severity). */
export const STATUS_COLOR: Record<InspectionStatus, string> = {
  new: '#0EA5E9',
  in_review: '#F59E0B',
  confirmed: '#EF4444',
  false_positive: '#94A3B8',
  assigned: '#8B5CF6',
  resolved: '#10B981',
}

export interface MapViewProps {
  points: LocationPoint[]
  interactive?: boolean
  onSelect?: (p: LocationPoint) => void
  selectedId?: number
}

function FitToPoints({ points }: { points: LocationPoint[] }) {
  const map = useMap()
  useEffect(() => {
    if (points.length === 1) map.setView([points[0].latitude, points[0].longitude], 16)
    else if (points.length > 1) {
      map.fitBounds(
        points.map((p) => [p.latitude, p.longitude] as [number, number]),
        { padding: [32, 32], maxZoom: 17 },
      )
    }
  }, [map, points])
  return null
}

/** Real GPS positions only (photo EXIF, stored on the user's request). Nothing is placed elsewhere. */
export default function MapViewInner({ points, interactive = true, onSelect, selectedId }: MapViewProps) {
  const first = points[0]
  return (
    <MapContainer
      center={first ? [first.latitude, first.longitude] : [0, 0]}
      zoom={first ? 15 : 2}
      scrollWheelZoom={interactive}
      dragging={interactive}
      zoomControl={interactive}
      doubleClickZoom={interactive}
      className="size-full"
      attributionControl
    >
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      <FitToPoints points={points} />
      {points.map((p) => {
        const selected = p.inspection_id === selectedId
        return (
          <CircleMarker
            key={p.inspection_id}
            center={[p.latitude, p.longitude]}
            radius={selected ? 11 : 7}
            pathOptions={{
              color: '#FFFFFF',
              weight: selected ? 3 : 1.5,
              fillColor: STATUS_COLOR[p.status],
              fillOpacity: 0.9,
            }}
            eventHandlers={{ click: () => onSelect?.(p) }}
          >
            {!onSelect && (
              <Popup>
                <div className="flex flex-col gap-0.5 font-sans">
                  <strong className="text-sm">Inspection #{p.inspection_id}</strong>
                  <span className="font-mono text-xs">
                    {p.region_count} regions · {p.status.replace('_', ' ')}
                    {p.severity ? ` · ${p.severity}` : ''}
                  </span>
                  <span className="text-xs">{p.original_filename ?? ''}</span>
                </div>
              </Popup>
            )}
          </CircleMarker>
        )
      })}
    </MapContainer>
  )
}
