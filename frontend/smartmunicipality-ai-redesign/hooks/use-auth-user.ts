'use client'

import { useEffect, useState } from 'react'
import { getCurrentUserId, onAuthUserChange } from '@/lib/api/auth-token'

/**
 * Current user id for keying client caches ({ ready: false } until known). Updates on
 * sign-in / sign-out / user switch so data cached for one user is never shown to another.
 */
export function useAuthUserId(): { userId: string | null; ready: boolean } {
  const [state, setState] = useState<{ userId: string | null; ready: boolean }>({ userId: null, ready: false })

  useEffect(() => {
    let active = true
    void getCurrentUserId().then((userId) => active && setState({ userId, ready: true }))
    const unsubscribe = onAuthUserChange((userId) => active && setState({ userId, ready: true }))
    return () => {
      active = false
      unsubscribe()
    }
  }, [])

  return state
}
