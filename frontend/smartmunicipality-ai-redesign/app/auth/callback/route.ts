import { NextResponse, type NextRequest } from 'next/server'
import { getSafeAuthRedirectPath } from '@/lib/supabase/auth-redirect'
import { isSupabaseConfigured } from '@/lib/supabase/config'
import { createClient } from '@/lib/supabase/server'

export async function GET(request: NextRequest) {
  const code = request.nextUrl.searchParams.get('code')
  const nextPath = getSafeAuthRedirectPath(request.nextUrl.searchParams.get('next'))

  if (!isSupabaseConfigured()) {
    return NextResponse.redirect(new URL('/login?setup=supabase', request.url))
  }

  if (code) {
    try {
      const supabase = await createClient()
      const { error } = await supabase.auth.exchangeCodeForSession(code)
      if (!error) {
        return NextResponse.redirect(new URL(nextPath, request.url))
      }
    } catch {
      return NextResponse.redirect(new URL('/login?error=auth-callback', request.url))
    }
  }

  return NextResponse.redirect(new URL('/login?error=auth-callback', request.url))
}
