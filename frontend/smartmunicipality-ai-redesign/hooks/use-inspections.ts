'use client'

import useSWR from 'swr'
import { useAuthUserId } from '@/hooks/use-auth-user'
import { inspectionsApi, teamsApi } from '@/lib/api/client'
import type { InspectionListQuery, TrendBucket } from '@/lib/api/types'
import { INSPECTIONS_CACHE_KEY, inspectionsKey } from '@/lib/inspections-cache'

/**
 * Per-user data hooks for persisted inspections. Every SWR key starts with
 * ['inspections', <userId>, ...]: data cached for one user is never shown to another, and
 * `mutate(key => key[0] === 'inspections')` refreshes every view after a new analysis.
 */
const OPTIONS = { revalidateOnFocus: false, shouldRetryOnError: false, keepPreviousData: false } as const

function useUserKey(...parts: (string | number)[]) {
  const { userId, ready } = useAuthUserId()
  return { key: ready && userId ? ([INSPECTIONS_CACHE_KEY, userId, ...parts] as const) : null, userId, ready }
}

export function useInspectionStats() {
  const { key, userId, ready } = useUserKey('stats')
  return { ...useSWR(key, () => inspectionsApi.stats(), OPTIONS), userId, ready }
}

export function useInspectionTrends(bucket: TrendBucket, periods: number) {
  const { key, userId, ready } = useUserKey('trends', bucket, periods)
  return { ...useSWR(key, () => inspectionsApi.trends(bucket, periods), OPTIONS), userId, ready }
}

export function useInspectionLocations(limit = 500) {
  const { key, userId, ready } = useUserKey('locations', limit)
  return { ...useSWR(key, () => inspectionsApi.locations(limit), OPTIONS), userId, ready }
}

export function useInspectionList(query: InspectionListQuery) {
  const { userId, ready } = useAuthUserId()
  const key = ready ? inspectionsKey(userId, query) : null
  return { ...useSWR(key, () => inspectionsApi.list(query), { ...OPTIONS, revalidateOnMount: true }), userId, ready }
}

export function useInspectionDetail(id: number | null) {
  const { key, userId, ready } = useUserKey('detail', id ?? 0)
  return { ...useSWR(id === null ? null : key, () => inspectionsApi.get(id as number), OPTIONS), userId, ready }
}

/** Teams of the signed-in user. Pass `enabled=false` when /health reports features.teams=false. */
export function useTeams(enabled: boolean, includeInactive = false) {
  const { key, userId, ready } = useUserKey('teams', includeInactive ? 'all' : 'active')
  return { ...useSWR(enabled ? key : null, () => teamsApi.list(includeInactive), OPTIONS), userId, ready }
}
