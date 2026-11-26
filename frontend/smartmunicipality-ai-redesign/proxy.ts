import { NextResponse, type NextRequest } from 'next/server'
import { isLocalAuthMode } from '@/lib/auth-mode'
import { updateSupabaseSession } from '@/lib/supabase/session-proxy'

const AUTH_ENTRY_ROUTES = new Set(['/login', '/sign-up', '/forgot-password', '/reset-password'])

/** Same limit as experimental.proxyClientMaxBodySize in next.config.mjs (image limit + 1 MB). */
const RELAY_MAX_BODY_BYTES = ((Number(process.env.NEXT_PUBLIC_MAX_UPLOAD_MB) || 15) + 1) * 1024 * 1024

export function proxy(request: NextRequest) {
  // Docker relay (/api/backend/* -> API): Next.js forwards at most RELAY_MAX_BODY_BYTES, so a
  // larger body would leave the API waiting for the rest. Refuse it at once, like the API does.
  if (request.nextUrl.pathname.startsWith('/api/backend/')) {
    const length = Number(request.headers.get('content-length') ?? 0)
    if (length > RELAY_MAX_BODY_BYTES) {
      return NextResponse.json(
        { code: 'FILE_TOO_LARGE', message: 'Request body too large.', detail: { max_bytes: RELAY_MAX_BODY_BYTES } },
        { status: 413 },
      )
    }
    return NextResponse.next()
  }

  if (isLocalAuthMode()) {
    // No accounts in local mode: auth pages lead straight to the workspace.
    if (AUTH_ENTRY_ROUTES.has(request.nextUrl.pathname)) {
      return NextResponse.redirect(new URL('/dashboard', request.url))
    }
    return NextResponse.next()
  }

  return updateSupabaseSession(request)
}

export const config = {
  matcher: ['/', '/dashboard/:path*', '/login', '/sign-up', '/forgot-password', '/reset-password', '/api/backend/:path*'],
}
