'use client'

import { createClient } from '@/lib/supabase/client'
import { isSupabaseConfigured } from '@/lib/supabase/config'

/**
 * Access token of the signed-in Supabase user, sent to the FastAPI backend as
 * `Authorization: Bearer <token>` on protected routes (/inspections).
 *
 * The token comes from the Supabase session managed by @supabase/ssr (cookies); it is never
 * stored elsewhere nor logged. Only the public (publishable) key is used in the browser.
 * Returns null when Supabase is not configured (AUTH_MODE=local) or nobody is signed in:
 * the request is then sent without the header and the backend decides (401 in supabase mode).
 */
export async function getAccessToken(): Promise<string | null> {
  if (!isSupabaseConfigured()) return null
  try {
    const { data } = await createClient().auth.getSession()
    return data.session?.access_token ?? null
  } catch {
    return null
  }
}

/**
 * Identity of the signed-in user, used only to key client-side caches (so one user never sees
 * another user's cached data). Never sent to the API: the backend derives the owner from the
 * verified token. 'local' when Supabase is not configured (AUTH_MODE=local).
 */
export async function getCurrentUserId(): Promise<string | null> {
  if (!isSupabaseConfigured()) return 'local'
  try {
    const { data } = await createClient().auth.getSession()
    return data.session?.user?.id ?? null
  } catch {
    return null
  }
}

/** Calls `listener` with the new user id on sign-in, sign-out, user switch. Returns an unsubscribe. */
export function onAuthUserChange(listener: (userId: string | null) => void): () => void {
  if (!isSupabaseConfigured()) return () => {}
  try {
    const { data } = createClient().auth.onAuthStateChange((_event, session) => listener(session?.user?.id ?? null))
    return () => data.subscription.unsubscribe()
  } catch {
    return () => {}
  }
}

/** Forces a session refresh (after a 401) and returns the new access token, if any. */
export async function refreshAccessToken(): Promise<string | null> {
  if (!isSupabaseConfigured()) return null
  try {
    const { data, error } = await createClient().auth.refreshSession()
    if (error) return null
    return data.session?.access_token ?? null
  } catch {
    return null
  }
}
