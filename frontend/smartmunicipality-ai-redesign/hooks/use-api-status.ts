'use client'

import useSWR from 'swr'
import { api, isApiConfigured } from '@/lib/api/client'

/** online = API up and model loaded; degraded = API up but model not loaded (predictions answer 503). */
export type ApiConnection = 'not_configured' | 'checking' | 'online' | 'degraded' | 'offline'

export function useApiStatus() {
  const configured = isApiConfigured()
  const { data, error, isLoading, mutate } = useSWR(configured ? 'api/health' : null, () => api.health(), {
    refreshInterval: 30_000,
    shouldRetryOnError: false,
    revalidateOnFocus: false,
  })

  let state: ApiConnection = 'not_configured'
  if (configured) {
    if (error) state = 'offline'
    else if (isLoading || !data) state = 'checking'
    else state = data.model_loaded ? 'online' : 'degraded'
  }

  return { state, health: data, error: error as Error | undefined, refresh: mutate }
}

export function useModelMetadata() {
  return useSWR(isApiConfigured() ? 'api/model/metadata' : null, () => api.modelMetadata(), {
    shouldRetryOnError: false,
    revalidateOnFocus: false,
  })
}
