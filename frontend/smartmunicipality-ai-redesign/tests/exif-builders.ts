/**
 * Builders of minimal, synthetic image files carrying (or not) a GPS EXIF block, for tests.
 * Layout follows TIFF 6.0 / EXIF 2.3: IFD0 with a GPSInfo pointer, GPS IFD with refs + rationals.
 */

export type Dms = [number, number, number]
export interface GpsSpec {
  latRef?: string
  lat?: Dms
  lonRef?: string
  lon?: Dms
}

/** TIFF block ("II*\0" or "MM\0*") whose GPS IFD contains the given entries. */
export function tiffWithGps(gps: GpsSpec, littleEndian = true): Uint8Array {
  const entries: { tag: number; type: number; count: number; inline?: number[]; rationals?: Dms }[] = []
  if (gps.latRef !== undefined) entries.push({ tag: 1, type: 2, count: 2, inline: [gps.latRef.charCodeAt(0), 0] })
  if (gps.lat) entries.push({ tag: 2, type: 5, count: 3, rationals: gps.lat })
  if (gps.lonRef !== undefined) entries.push({ tag: 3, type: 2, count: 2, inline: [gps.lonRef.charCodeAt(0), 0] })
  if (gps.lon) entries.push({ tag: 4, type: 5, count: 3, rationals: gps.lon })

  const ifd0 = 8
  const gpsIfd = ifd0 + 2 + 12 + 4
  let data = gpsIfd + 2 + entries.length * 12 + 4
  const size = data + entries.filter((e) => e.rationals).length * 24
  const buf = new DataView(new ArrayBuffer(size))
  const le = littleEndian
  buf.setUint16(0, le ? 0x4949 : 0x4d4d)
  buf.setUint16(2, 42, le)
  buf.setUint32(4, ifd0, le)
  // IFD0: one entry, GPSInfo (0x8825, LONG, 1) -> offset of the GPS IFD
  buf.setUint16(ifd0, 1, le)
  buf.setUint16(ifd0 + 2, 0x8825, le)
  buf.setUint16(ifd0 + 4, 4, le)
  buf.setUint32(ifd0 + 6, 1, le)
  buf.setUint32(ifd0 + 10, gpsIfd, le)
  buf.setUint32(ifd0 + 14, 0, le)
  buf.setUint16(gpsIfd, entries.length, le)
  entries.forEach((e, i) => {
    const o = gpsIfd + 2 + i * 12
    buf.setUint16(o, e.tag, le)
    buf.setUint16(o + 2, e.type, le)
    buf.setUint32(o + 4, e.count, le)
    if (e.inline) e.inline.forEach((b, k) => buf.setUint8(o + 8 + k, b))
    if (e.rationals) {
      buf.setUint32(o + 8, data, le)
      e.rationals.forEach((v, k) => {
        // value * 10000 / 10000 keeps 4 decimals of seconds
        buf.setUint32(data + k * 8, Math.round(v * 10000), le)
        buf.setUint32(data + k * 8 + 4, 10000, le)
      })
      data += 24
    }
  })
  buf.setUint32(gpsIfd + 2 + entries.length * 12, 0, le)
  return new Uint8Array(buf.buffer)
}

function concat(...parts: (Uint8Array | number[])[]) {
  const arrays = parts.map((p) => (p instanceof Uint8Array ? p : Uint8Array.from(p)))
  const out = new Uint8Array(arrays.reduce((n, a) => n + a.length, 0))
  let o = 0
  for (const a of arrays) {
    out.set(a, o)
    o += a.length
  }
  return out
}

const ascii = (s: string) => Array.from(s, (c) => c.charCodeAt(0))
const be32 = (n: number) => [(n >>> 24) & 255, (n >>> 16) & 255, (n >>> 8) & 255, n & 255]
const le32 = (n: number) => [n & 255, (n >>> 8) & 255, (n >>> 16) & 255, (n >>> 24) & 255]

/** JPEG: SOI, optional APP1 Exif, a JFIF APP0, SOS, EOI (image data irrelevant to the reader). */
export function jpegBytes(tiff?: Uint8Array): Uint8Array {
  const app0 = concat([0xff, 0xe0, 0x00, 0x10], ascii('JFIF\0'), [1, 1, 0, 0, 1, 0, 1, 0, 0])
  const app1 = tiff ? concat([0xff, 0xe1], [((tiff.length + 8) >> 8) & 255, (tiff.length + 8) & 255], ascii('Exif\0\0'), tiff) : new Uint8Array()
  return concat([0xff, 0xd8], app0, app1, [0xff, 0xda, 0x00, 0x02, 0x00, 0x00, 0xff, 0xd9])
}

function pngChunk(type: string, data: Uint8Array | number[]) {
  const d = data instanceof Uint8Array ? data : Uint8Array.from(data)
  return concat(be32(d.length), ascii(type), d, [0, 0, 0, 0]) // CRC not checked by the reader
}

/** PNG: signature, IHDR, optional eXIf (raw TIFF), IEND. */
export function pngBytes(tiff?: Uint8Array): Uint8Array {
  return concat(
    [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a],
    pngChunk('IHDR', [0, 0, 0, 1, 0, 0, 0, 1, 8, 2, 0, 0, 0]),
    tiff ? pngChunk('eXIf', tiff) : new Uint8Array(),
    pngChunk('IEND', []),
  )
}

/** WebP: RIFF header, optional EXIF chunk. */
export function webpBytes(tiff?: Uint8Array): Uint8Array {
  const exif = tiff ? concat(ascii('EXIF'), le32(tiff.length), tiff, tiff.length % 2 ? [0] : []) : new Uint8Array()
  const body = concat(ascii('WEBP'), exif)
  return concat(ascii('RIFF'), le32(body.length), body)
}

export const PARIS: GpsSpec = { latRef: 'N', lat: [48, 51, 30], lonRef: 'E', lon: [2, 17, 40] }
export const RIO: GpsSpec = { latRef: 'S', lat: [22, 54, 0], lonRef: 'W', lon: [43, 12, 0] }

export function toArrayBuffer(bytes: Uint8Array): ArrayBuffer {
  return bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) as ArrayBuffer
}
