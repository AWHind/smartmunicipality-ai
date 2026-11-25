/**
 * Authentication mode of the frontend, read on the server at runtime.
 *
 *   AUTH_MODE=supabase (default)  /dashboard requires a Supabase session.
 *   AUTH_MODE=local               dashboard open without sign-in, with a visible banner.
 *                                 DEVELOPMENT AND TESTS ONLY: ignored in production builds
 *                                 (NODE_ENV=production), where Supabase Auth is always required.
 *
 * Any other value falls back to Supabase, so a typo never disables authentication.
 */
export type AuthMode = 'supabase' | 'local'

export function getAuthMode(): AuthMode {
  const requested = process.env.AUTH_MODE?.trim().toLowerCase() === 'local' ? 'local' : 'supabase'
  if (requested === 'local' && process.env.NODE_ENV === 'production') return 'supabase'
  return requested
}

export function isLocalAuthMode(): boolean {
  return getAuthMode() === 'local'
}

/** True when AUTH_MODE=local was requested but refused because this is a production build. */
export function isLocalAuthRefused(): boolean {
  return process.env.AUTH_MODE?.trim().toLowerCase() === 'local' && process.env.NODE_ENV === 'production'
}
