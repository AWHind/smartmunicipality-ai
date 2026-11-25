'use client'

import { ShieldAlert } from 'lucide-react'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { useApiStatus } from '@/hooks/use-api-status'

/**
 * Compares the frontend authentication mode with the mode the API really enforces (/health).
 * A mismatch is shown, never hidden: with an API in local mode, inspections are NOT isolated per
 * user; with a frontend in local mode against a protected API, saved data requests answer 401.
 */
export function AuthConsistencyBanner({ frontendLocal }: { frontendLocal: boolean }) {
  const { health } = useApiStatus()
  const backend = health?.auth_mode
  if (!backend) return null
  if (backend === 'local' && !frontendLocal) {
    return (
      <Alert variant="destructive" className="mb-6" data-testid="auth-mismatch">
        <ShieldAlert aria-hidden />
        <AlertTitle>The API runs without authentication</AlertTitle>
        <AlertDescription>
          The inference API is in AUTH_MODE=local: it ignores sign-ins, so inspections are not separated between
          users. Configure the API with AUTH_MODE=supabase before using real accounts.
        </AlertDescription>
      </Alert>
    )
  }
  if (backend === 'supabase' && frontendLocal) {
    return (
      <Alert className="mb-6" data-testid="auth-mismatch">
        <ShieldAlert aria-hidden />
        <AlertTitle>Sign-in required by the API</AlertTitle>
        <AlertDescription>
          This frontend runs in local mode (no sign-in), but the API requires a Supabase session: saving and reading
          inspections will be refused (401). Use AUTH_MODE=supabase on the frontend.
        </AlertDescription>
      </Alert>
    )
  }
  return null
}
