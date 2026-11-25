/**
 * Client-side checks before upload. The API remains the authority: it re-validates the file
 * (HTTP 400 INVALID_IMAGE, 413 FILE_TOO_LARGE); these checks only give earlier feedback.
 */

export const ACCEPTED_IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/webp'] as const
export const ACCEPTED_EXTENSIONS = ['.jpg', '.jpeg', '.png', '.webp'] as const

/** Matches the API default (MAX_UPLOAD_MB=15); override with NEXT_PUBLIC_MAX_UPLOAD_MB. */
export function maxUploadBytes(): number {
  const mb = Number(process.env.NEXT_PUBLIC_MAX_UPLOAD_MB ?? '15')
  return (Number.isFinite(mb) && mb > 0 ? mb : 15) * 1024 * 1024
}

export type ValidationResult = { ok: true } | { ok: false; reason: string }

export function validateImageFile(file: Pick<File, 'name' | 'size' | 'type'>): ValidationResult {
  const name = file.name.toLowerCase()
  const typeOk = (ACCEPTED_IMAGE_TYPES as readonly string[]).includes(file.type)
  const extOk = ACCEPTED_EXTENSIONS.some((ext) => name.endsWith(ext))
  if (!typeOk && !(file.type === '' && extOk)) {
    return { ok: false, reason: 'Unsupported file type. Use a JPG, PNG or WebP image.' }
  }
  if (file.size === 0) return { ok: false, reason: 'This file is empty.' }
  const max = maxUploadBytes()
  if (file.size > max) {
    return { ok: false, reason: `This file is larger than ${Math.round(max / (1024 * 1024))} MB.` }
  }
  return { ok: true }
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}
