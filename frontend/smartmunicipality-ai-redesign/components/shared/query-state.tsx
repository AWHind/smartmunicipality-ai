'use client'

import Link from 'next/link'
import { AlertCircle, LogIn, RefreshCw } from 'lucide-react'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { ApiError, describeApiError } from '@/lib/api/client'

/**
 * Shared loading / signed-out / error states for authenticated data views.
 * 401 → session expired (sign-in link, no retry loop); other errors → message + Retry.
 */
export function QueryState({
  ready,
  userId,
  error,
  isLoading,
  onRetry,
  label,
  rows = 3,
  children,
}: {
  ready: boolean
  userId: string | null
  error: unknown
  isLoading: boolean
  onRetry: () => void
  label: string
  rows?: number
  children: React.ReactNode
}) {
  if (ready && !userId) {
    return (
      <Alert data-testid="signed-out">
        <LogIn aria-hidden />
        <AlertTitle>Not signed in</AlertTitle>
        <AlertDescription>
          Sign in to see your data. <Link href="/login" className="underline">Go to sign in</Link>
        </AlertDescription>
      </Alert>
    )
  }
  if (error) {
    const unauthorized = error instanceof ApiError && error.status === 401
    return (
      <Alert variant="destructive" data-testid="query-error">
        <AlertCircle aria-hidden />
        <AlertTitle>{unauthorized ? 'Session expired' : `Could not load ${label}`}</AlertTitle>
        <AlertDescription className="flex flex-col items-start gap-2">
          <span>{describeApiError(error)}</span>
          {unauthorized ? (
            <Link href="/login" className="underline">
              Sign in again
            </Link>
          ) : (
            <Button size="sm" variant="outline" onClick={onRetry}>
              <RefreshCw data-icon="inline-start" aria-hidden />
              Retry
            </Button>
          )}
        </AlertDescription>
      </Alert>
    )
  }
  if (!ready || isLoading) {
    return (
      <div className="flex flex-col gap-2" role="status" aria-label={`Loading ${label}`}>
        {Array.from({ length: rows }, (_, i) => (
          <Skeleton key={i} className="h-9 w-full" />
        ))}
      </div>
    )
  }
  return <>{children}</>
}
