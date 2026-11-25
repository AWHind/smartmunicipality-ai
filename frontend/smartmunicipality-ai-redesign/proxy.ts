import { NextResponse, type NextRequest } from 'next/server'
import { isLocalAuthMode } from '@/lib/auth-mode'
import { updateSupabaseSession } from '@/lib/supabase/session-proxy'

const AUTH_ENTRY_ROUTES = new Set(['/login', '/sign-up', '/forgot-password', '/reset-password'])

export function proxy(request: NextRequest) {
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
  matcher: ['/', '/dashboard/:path*', '/login', '/sign-up', '/forgot-password', '/reset-password'],
}
