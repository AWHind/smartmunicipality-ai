import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'

export function SupabaseSetupAlert() {
  return (
    <Alert variant="destructive">
      <AlertTitle>Supabase Auth is not configured</AlertTitle>
      <AlertDescription>
        Connect the Supabase integration in v0 Settings and ensure the project exposes
        NEXT_PUBLIC_SUPABASE_URL plus NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY or
        NEXT_PUBLIC_SUPABASE_ANON_KEY. See .env.example for the variable names.
      </AlertDescription>
    </Alert>
  )
}
