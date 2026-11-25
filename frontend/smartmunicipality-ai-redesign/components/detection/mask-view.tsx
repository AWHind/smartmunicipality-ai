'use client'

import { useEffect, useRef, useState } from 'react'

/**
 * Displays the class-index mask returned by the API (grayscale PNG, value = class index) with
 * the class palette. Pure display: the mask itself comes from the model, nothing is inferred here.
 */
export function MaskView({
  maskPng,
  palette,
  width,
  height,
  label,
}: {
  maskPng: string
  /** RGB color per class index (index 0 = background). */
  palette: [number, number, number][]
  width: number
  height: number
  label: string
}) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let cancelled = false
    const img = new Image()
    img.onload = () => {
      const canvas = canvasRef.current
      const ctx = canvas?.getContext('2d')
      if (cancelled || !canvas || !ctx) return
      canvas.width = img.naturalWidth
      canvas.height = img.naturalHeight
      ctx.drawImage(img, 0, 0)
      const data = ctx.getImageData(0, 0, canvas.width, canvas.height)
      const px = data.data
      for (let i = 0; i < px.length; i += 4) {
        const color = palette[px[i]] ?? [255, 0, 255]
        px[i] = color[0]
        px[i + 1] = color[1]
        px[i + 2] = color[2]
        px[i + 3] = 255
      }
      ctx.putImageData(data, 0, 0)
    }
    img.onerror = () => !cancelled && setFailed(true)
    img.src = maskPng
    return () => {
      cancelled = true
    }
  }, [maskPng, palette])

  return (
    <div className="relative w-full overflow-hidden rounded-lg bg-forest" style={{ aspectRatio: `${width} / ${height}` }}>
      {failed ? (
        <p className="absolute inset-0 grid place-items-center text-sm text-forest-foreground">Mask could not be decoded.</p>
      ) : (
        <canvas ref={canvasRef} role="img" aria-label={label} className="absolute inset-0 size-full [image-rendering:pixelated]" />
      )}
    </div>
  )
}
