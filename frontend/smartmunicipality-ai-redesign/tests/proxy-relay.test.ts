// @vitest-environment node
import { NextRequest } from 'next/server'
import { describe, expect, it, vi } from 'vitest'

const session = vi.hoisted(() => ({ update: vi.fn() }))
vi.mock('@/lib/supabase/session-proxy', () => ({ updateSupabaseSession: session.update }))

import { config, proxy } from '@/proxy'

const LIMIT = 16 * 1024 * 1024 // MAX_UPLOAD_MB (15) + 1 MB

function relay(bytes: number) {
  return new NextRequest('http://localhost:3000/api/backend/predict', {
    method: 'POST',
    headers: { 'content-length': String(bytes) },
  })
}

describe('relais Docker /api/backend', () => {
  it('est couvert par le matcher du proxy', () => {
    expect(config.matcher).toContain('/api/backend/:path*')
  })

  it('refuse immédiatement un corps trop grand (413), sans attendre l’API', async () => {
    const res = proxy(relay(LIMIT + 1)) as Response
    expect(res.status).toBe(413)
    expect(await res.json()).toMatchObject({ code: 'FILE_TOO_LARGE' })
    expect(session.update).not.toHaveBeenCalled()
  })

  it('laisse passer un envoi autorisé vers l’API, sans toucher à la session Supabase', () => {
    const res = proxy(relay(14 * 1000 * 1000)) as Response
    expect(res.status).toBe(200)
    expect(res.headers.get('x-middleware-next')).toBe('1')
    expect(session.update).not.toHaveBeenCalled()
  })
})
