import { existsSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import { readGpsFromBytes, readGpsFromFile } from '@/lib/exif-gps'
import { PARIS, RIO, jpegBytes, pngBytes, tiffWithGps, toArrayBuffer, webpBytes } from './exif-builders'

const read = (bytes: Uint8Array) => readGpsFromBytes(toArrayBuffer(bytes))

describe('browser GPS EXIF reader', () => {
  it.each([
    ['JPEG little-endian', jpegBytes(tiffWithGps(PARIS, true))],
    ['JPEG big-endian', jpegBytes(tiffWithGps(PARIS, false))],
    ['PNG eXIf', pngBytes(tiffWithGps(PARIS))],
    ['WebP EXIF', webpBytes(tiffWithGps(PARIS))],
  ])('reads coordinates from %s', (_name, bytes) => {
    const gps = read(bytes)
    expect(gps?.latitude).toBeCloseTo(48.8583333, 6)
    expect(gps?.longitude).toBeCloseTo(2.2944444, 6)
  })

  it('applies S and W hemispheres', () => {
    const gps = read(jpegBytes(tiffWithGps(RIO)))
    expect(gps?.latitude).toBeCloseTo(-22.9, 6)
    expect(gps?.longitude).toBeCloseTo(-43.2, 6)
  })

  it.each([
    ['JPEG without EXIF', jpegBytes()],
    ['PNG without eXIf', pngBytes()],
    ['WebP without EXIF', webpBytes()],
    ['missing references', jpegBytes(tiffWithGps({ lat: PARIS.lat, lon: PARIS.lon }))],
    ['missing longitude', jpegBytes(tiffWithGps({ latRef: 'N', lat: PARIS.lat, lonRef: 'E' }))],
    ['(0, 0) = no fix', jpegBytes(tiffWithGps({ latRef: 'N', lat: [0, 0, 0], lonRef: 'E', lon: [0, 0, 0] }))],
    ['invalid reference', jpegBytes(tiffWithGps({ ...PARIS, latRef: 'X' }))],
    ['latitude out of range', jpegBytes(tiffWithGps({ ...PARIS, lat: [95, 0, 0] }))],
    ['not an image', new TextEncoder().encode('hello world, not an image')],
    ['truncated EXIF', jpegBytes(tiffWithGps(PARIS)).slice(0, 40)],
    ['empty', new Uint8Array()],
  ])('returns null for %s (never estimates)', (_name, bytes) => {
    expect(read(bytes)).toBeNull()
  })

  it('reads a File through FileReader without uploading anything', async () => {
    const file = new File([pngBytes(tiffWithGps(PARIS))], 'x.png', { type: 'image/png' })
    expect((await readGpsFromFile(file))?.latitude).toBeCloseTo(48.8583333, 6)
    expect(await readGpsFromFile(new File([jpegBytes()], 'y.jpg', { type: 'image/jpeg' }))).toBeNull()
  })

  // Same image and expected values as the backend (backend/app/gps.py), VALIDATION split only.
  const VALIDATION_PHOTO = resolve(process.cwd(), '../../data/validation/crack500/images/20160222_080850.jpg')
  it.skipIf(!existsSync(VALIDATION_PHOTO))('matches the backend on a real validation photo', () => {
    const bytes = new Uint8Array(readFileSync(VALIDATION_PHOTO))
    const gps = read(bytes)
    expect(gps?.latitude).toBeCloseTo(39.9725659, 6)
    expect(gps?.longitude).toBeCloseTo(-75.1598081, 6)
  })
})
