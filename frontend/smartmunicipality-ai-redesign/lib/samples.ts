/**
 * Illustrative images (generated artwork, not from Pothole Mix v2). They carry NO precomputed
 * result: on the road page they are sent to the real API like any upload.
 */
export interface SampleImage {
  id: string
  src: string
  title: string
}

export const ROAD_SAMPLES: SampleImage[] = [
  { id: 'road-aerial', src: '/images/road-1.png', title: 'Aerial survey (illustration)' },
  { id: 'road-street', src: '/images/road-2.png', title: 'Street-level capture (illustration)' },
]

export const WASTE_SAMPLES: SampleImage[] = [
  { id: 'waste-corner', src: '/images/waste-1.png', title: 'Street corner (illustration)' },
  { id: 'waste-lot', src: '/images/waste-2.png', title: 'Vacant lot (illustration)' },
]
