/**
 * Browser-side check of the GPS EXIF block of an image, BEFORE upload. Informative only: the API
 * remains the authority (backend/app/gps.py decides what is stored). Same rules as the backend:
 * latitude/longitude AND their N/S, E/W references must be present; degrees/minutes/seconds
 * rationals are converted to decimal degrees; out-of-range values and (0, 0) are rejected.
 * Nothing is ever estimated. Supported containers: JPEG (APP1 "Exif"), PNG (eXIf), WebP (EXIF).
 */

export interface GpsCoordinates {
  latitude: number
  longitude: number
}

const GPS_IFD_POINTER = 0x8825
const TAG_LAT_REF = 1
const TAG_LAT = 2
const TAG_LON_REF = 3
const TAG_LON = 4
const TYPE_ASCII = 2
const TYPE_RATIONAL = 5

/** Parses a TIFF/EXIF block (starting with "II*\0" or "MM\0*") and returns its GPS position. */
export function gpsFromTiff(view: DataView, start: number, length: number): GpsCoordinates | null {
  const end = start + length
  if (length < 8 || end > view.byteLength) return null
  const order = view.getUint16(start)
  const little = order === 0x4949 ? true : order === 0x4d4d ? false : null
  if (little === null || view.getUint16(start + 2, little) !== 42) return null
  const u16 = (o: number) => view.getUint16(start + o, little)
  const u32 = (o: number) => view.getUint32(start + o, little)
  const inside = (o: number, n: number) => o >= 0 && start + o + n <= end

  type Entry = { type: number; count: number; valueOffset: number }
  const readIfd = (offset: number): Map<number, Entry> | null => {
    if (!inside(offset, 2)) return null
    const n = u16(offset)
    if (!inside(offset + 2, n * 12)) return null
    const entries = new Map<number, Entry>()
    for (let i = 0; i < n; i++) {
      const e = offset + 2 + i * 12
      const type = u16(e + 2)
      const count = u32(e + 4)
      const size = type === TYPE_RATIONAL ? 8 * count : type === TYPE_ASCII ? count : 4
      // values of 4 bytes or less are stored inline in the entry
      entries.set(u16(e), { type, count, valueOffset: size <= 4 ? e + 8 : u32(e + 8) })
    }
    return entries
  }

  const ifd0 = readIfd(u32(4))
  const pointer = ifd0?.get(GPS_IFD_POINTER)
  if (!pointer || !inside(pointer.valueOffset, 4)) return null
  // GPSInfo is a LONG stored inline: its value is the offset of the GPS IFD
  const gps = readIfd(u32(pointer.valueOffset))
  if (!gps) return null

  const ascii = (tag: number) => {
    const e = gps.get(tag)
    if (!e || e.type !== TYPE_ASCII || !inside(e.valueOffset, 1)) return null
    return String.fromCharCode(view.getUint8(start + e.valueOffset)).toUpperCase()
  }
  const dms = (tag: number) => {
    const e = gps.get(tag)
    if (!e || e.type !== TYPE_RATIONAL || e.count < 3 || !inside(e.valueOffset, 24)) return null
    const parts = [0, 1, 2].map((k) => {
      const den = u32(e.valueOffset + k * 8 + 4)
      return den === 0 ? NaN : u32(e.valueOffset + k * 8) / den
    })
    return parts[0] + parts[1] / 60 + parts[2] / 3600
  }

  const latRef = ascii(TAG_LAT_REF)
  const lonRef = ascii(TAG_LON_REF)
  let lat = dms(TAG_LAT)
  let lon = dms(TAG_LON)
  if (lat === null || lon === null || !latRef || !lonRef) return null
  if (!['N', 'S'].includes(latRef) || !['E', 'W'].includes(lonRef)) return null
  if (latRef === 'S') lat = -lat
  if (lonRef === 'W') lon = -lon
  if (!Number.isFinite(lat) || !Number.isFinite(lon)) return null
  if (lat < -90 || lat > 90 || lon < -180 || lon > 180) return null
  if (lat === 0 && lon === 0) return null
  return { latitude: Math.round(lat * 1e7) / 1e7, longitude: Math.round(lon * 1e7) / 1e7 }
}

function fromJpeg(view: DataView): GpsCoordinates | null {
  let o = 2
  while (o + 4 <= view.byteLength && view.getUint8(o) === 0xff) {
    const marker = view.getUint8(o + 1)
    if (marker === 0xd9 || marker === 0xda) break // end of image / start of scan
    const size = view.getUint16(o + 2)
    if (size < 2) break
    // APP1 "Exif\0\0"
    if (marker === 0xe1 && o + 10 <= view.byteLength && view.getUint32(o + 4) === 0x45786966 && view.getUint16(o + 8) === 0) {
      const found = gpsFromTiff(view, o + 10, size - 8)
      if (found) return found
    }
    o += 2 + size
  }
  return null
}

function fromPng(view: DataView): GpsCoordinates | null {
  let o = 8
  while (o + 12 <= view.byteLength) {
    const length = view.getUint32(o)
    const type = view.getUint32(o + 4)
    if (type === 0x65584966) return gpsFromTiff(view, o + 8, length) // "eXIf"
    if (type === 0x49454e44) break // "IEND"
    o += 12 + length
  }
  return null
}

function fromWebp(view: DataView): GpsCoordinates | null {
  let o = 12
  while (o + 8 <= view.byteLength) {
    const type = view.getUint32(o)
    const length = view.getUint32(o + 4, true)
    if (type === 0x45584946) {
      // "EXIF" (some writers keep the "Exif\0\0" prefix)
      const prefixed = length >= 6 && view.getUint32(o + 8) === 0x45786966
      return gpsFromTiff(view, o + 8 + (prefixed ? 6 : 0), length - (prefixed ? 6 : 0))
    }
    o += 8 + length + (length % 2)
  }
  return null
}

/** GPS position found in the image bytes, or null (also for unknown formats or corrupt data). */
export function readGpsFromBytes(buffer: ArrayBuffer): GpsCoordinates | null {
  const view = new DataView(buffer)
  try {
    if (view.byteLength >= 4 && view.getUint16(0) === 0xffd8) return fromJpeg(view)
    if (view.byteLength >= 8 && view.getUint32(0) === 0x89504e47 && view.getUint32(4) === 0x0d0a1a0a) return fromPng(view)
    if (view.byteLength >= 12 && view.getUint32(0) === 0x52494646 && view.getUint32(8) === 0x57454250) return fromWebp(view)
  } catch {
    return null
  }
  return null
}

function readAsArrayBuffer(file: Blob): Promise<ArrayBuffer> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(reader.result as ArrayBuffer)
    reader.onerror = () => reject(reader.error ?? new Error('read failed'))
    reader.readAsArrayBuffer(file)
  })
}

/** Reads the file locally (nothing is uploaded) and returns its GPS EXIF position, or null. */
export async function readGpsFromFile(file: Blob): Promise<GpsCoordinates | null> {
  try {
    return readGpsFromBytes(await readAsArrayBuffer(file))
  } catch {
    return null
  }
}
