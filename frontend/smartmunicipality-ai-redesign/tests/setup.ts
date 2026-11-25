import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach, beforeEach, vi } from 'vitest'
import { resetHistoryCache } from '@/lib/history'

const isBrowserEnv = typeof window !== 'undefined'

if (isBrowserEnv) {
  /* jsdom gaps used by the components under test. */
  let blobId = 0
  Object.defineProperty(URL, 'createObjectURL', { writable: true, value: vi.fn(() => `blob:test/${++blobId}`) })
  Object.defineProperty(URL, 'revokeObjectURL', { writable: true, value: vi.fn() })

  class ResizeObserverStub {
    observe() {}
    unobserve() {}
    disconnect() {}
  }
  globalThis.ResizeObserver ??= ResizeObserverStub as unknown as typeof ResizeObserver

  class IntersectionObserverStub {
    readonly root = null
    readonly rootMargin = ''
    readonly thresholds = []
    observe() {}
    unobserve() {}
    disconnect() {}
    takeRecords() {
      return []
    }
  }
  globalThis.IntersectionObserver ??= IntersectionObserverStub as unknown as typeof IntersectionObserver

  if (!window.matchMedia) {
    window.matchMedia = (query: string) =>
      ({
        matches: false,
        media: query,
        onchange: null,
        addListener: () => {},
        removeListener: () => {},
        addEventListener: () => {},
        removeEventListener: () => {},
        dispatchEvent: () => false,
      }) as MediaQueryList
  }

  /** jsdom never loads images: emulate a successful decode (or a failure for names containing "broken"). */
  class TestImage {
    onload: (() => void) | null = null
    onerror: (() => void) | null = null
    naturalWidth = 640
    naturalHeight = 480
    set src(value: string) {
      queueMicrotask(() => (value.includes('broken') ? this.onerror?.() : this.onload?.()))
    }
  }
  vi.stubGlobal('Image', TestImage)

  beforeEach(() => {
    window.localStorage.clear()
    resetHistoryCache()
  })

  afterEach(() => {
    cleanup()
  })
}
