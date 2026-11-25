'use client'

import { useEffect, useRef, useState, type ComponentProps } from 'react'
import Image from 'next/image'
import { cn } from '@/lib/utils'

/**
 * Decorative illustrations (public/images) are not versioned in Git: their origin and licence
 * are not confirmed. When a file is missing, these components render nothing (FallbackImage) or a
 * neutral block of the same size (FallbackImg), so the surrounding design stays intact instead of
 * showing a broken-image icon. When the file exists, they behave exactly like next/image / <img>.
 */
function useImageFailure() {
  const ref = useRef<HTMLImageElement>(null)
  const [failed, setFailed] = useState(false)
  // An image that failed before hydration never fires onError on the client: check it on mount.
  useEffect(() => {
    const img = ref.current
    if (img && img.complete && img.naturalWidth === 0) setFailed(true)
  }, [])
  return { ref, failed, onError: () => setFailed(true) }
}

export function FallbackImage({ alt, ...props }: ComponentProps<typeof Image>) {
  const { ref, failed, onError } = useImageFailure()
  if (failed) return null
  return <Image {...props} alt={alt} ref={ref} onError={onError} />
}

export function FallbackImg({ className, alt = '', ...props }: ComponentProps<'img'>) {
  const { ref, failed, onError } = useImageFailure()
  if (failed) return <div aria-hidden className={cn(className, 'bg-muted')} />
  // eslint-disable-next-line @next/next/no-img-element -- local illustration, no optimisation needed
  return <img {...props} alt={alt} ref={ref} onError={onError} className={className} />
}
