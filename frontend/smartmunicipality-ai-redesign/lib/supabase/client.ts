'use client'

import { createBrowserClient } from '@supabase/ssr'
import type { SupabaseClient } from '@supabase/supabase-js'
import { getSupabaseConfig } from './config'

let browserClient: SupabaseClient | undefined

export function createClient() {
  if (browserClient) return browserClient

  const config = getSupabaseConfig()
  if (!config) {
    throw new Error('Supabase Auth is not configured for this project.')
  }

  browserClient = createBrowserClient(config.url, config.key, {
    cookieOptions: {
      secure: process.env.NODE_ENV === 'production',
      sameSite: 'lax',
    },
  })

  return browserClient
}
