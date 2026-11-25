import { createServerClient } from '@supabase/ssr'
import { cookies } from 'next/headers'
import { getSupabaseConfig } from './config'

export async function createClient() {
  const config = getSupabaseConfig()
  if (!config) {
    throw new Error('Supabase Auth is not configured for this project.')
  }

  const cookieStore = await cookies()

  return createServerClient(config.url, config.key, {
    cookieOptions: {
      secure: process.env.NODE_ENV === 'production',
      sameSite: 'lax',
    },
    cookies: {
      getAll() {
        return cookieStore.getAll()
      },
      setAll(cookiesToSet) {
        try {
          cookiesToSet.forEach(({ name, value, options }) => {
            cookieStore.set(name, value, options)
          })
        } catch {
          // Server Components cannot write cookies; the proxy refreshes them.
        }
      },
    },
  })
}
