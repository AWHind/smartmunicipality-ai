export function getSafeAuthRedirectPath(path?: string | null) {
  if (!path || !path.startsWith('/') || path.startsWith('//') || path.startsWith('/\\')) {
    return '/dashboard'
  }

  return path
}

export function getAuthCallbackUrl(nextPath = '/dashboard') {
  const fallback = `${window.location.origin}/auth/callback`
  const redirectUrl = new URL(
    process.env.NEXT_PUBLIC_DEV_SUPABASE_REDIRECT_URL || fallback,
    window.location.origin,
  )
  redirectUrl.searchParams.set('next', getSafeAuthRedirectPath(nextPath))
  return redirectUrl.toString()
}
