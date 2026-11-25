import { createServerClient } from '@supabase/ssr'
import { NextResponse, type NextRequest } from 'next/server'
import { getSupabaseConfig } from './config'

const AUTH_ENTRY_ROUTES = new Set(['/login', '/sign-up', '/forgot-password'])

function redirectWithCookies(url: URL, source: NextResponse) {
  const response = NextResponse.redirect(url)
  source.cookies.getAll().forEach((cookie) => response.cookies.set(cookie))
  return response
}

function loginUrl(request: NextRequest, setupRequired = false) {
  const url = request.nextUrl.clone()
  const next = `${url.pathname}${url.search}`
  url.pathname = '/login'
  url.search = ''
  if (setupRequired) url.searchParams.set('setup', 'supabase')
  else url.searchParams.set('next', next)
  return url
}

export async function updateSupabaseSession(request: NextRequest) {
  const pathname = request.nextUrl.pathname
  const isDashboardRoute = pathname.startsWith('/dashboard')
  const isResetRoute = pathname === '/reset-password'
  const config = getSupabaseConfig()

  if (!config) {
    if (isDashboardRoute || isResetRoute) {
      return NextResponse.redirect(loginUrl(request, true))
    }
    return NextResponse.next({ request })
  }

  let response = NextResponse.next({ request })
  const supabase = createServerClient(config.url, config.key, {
    cookieOptions: {
      secure: process.env.NODE_ENV === 'production',
      sameSite: 'lax',
    },
    cookies: {
      getAll() {
        return request.cookies.getAll()
      },
      setAll(cookiesToSet) {
        cookiesToSet.forEach(({ name, value }) => request.cookies.set(name, value))
        response = NextResponse.next({ request })
        cookiesToSet.forEach(({ name, value, options }) => {
          response.cookies.set(name, value, options)
        })
      },
    },
  })

  let user = null
  try {
    const { data } = await supabase.auth.getUser()
    user = data.user
  } catch {
    user = null
  }

  if ((isDashboardRoute || isResetRoute) && !user) {
    return redirectWithCookies(loginUrl(request), response)
  }

  if (user && (pathname === '/' || AUTH_ENTRY_ROUTES.has(pathname))) {
    const dashboardUrl = request.nextUrl.clone()
    dashboardUrl.pathname = '/dashboard'
    dashboardUrl.search = ''
    return redirectWithCookies(dashboardUrl, response)
  }

  return response
}
