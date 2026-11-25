'use client'

import { useState, type FormEvent } from 'react'
import { LoaderCircle, Save } from 'lucide-react'
import { useRouter } from 'next/navigation'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { PasswordField } from './password-field'
import { SupabaseSetupAlert } from './supabase-setup-alert'
import { createClient } from '@/lib/supabase/client'
import { isSupabaseConfigured } from '@/lib/supabase/config'

export function ResetPasswordForm() {
  const router = useRouter()
  const configured = isSupabaseConfigured()
  const [password, setPassword] = useState('')
  const [confirmation, setConfirmation] = useState('')
  const [passwordError, setPasswordError] = useState<string>()
  const [confirmationError, setConfirmationError] = useState<string>()
  const [formError, setFormError] = useState<string>()
  const [pending, setPending] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const nextPasswordError = !password
      ? 'Enter a new password.'
      : password.length < 8
        ? 'Use at least 8 characters.'
        : undefined
    const nextConfirmationError = !confirmation
      ? 'Confirm your new password.'
      : confirmation !== password
        ? 'Passwords do not match.'
        : undefined

    setPasswordError(nextPasswordError)
    setConfirmationError(nextConfirmationError)
    setFormError(undefined)
    if (nextPasswordError || nextConfirmationError || !configured) return

    setPending(true)
    try {
      const { error } = await createClient().auth.updateUser({ password })
      if (error) {
        setFormError(
          error.code === 'weak_password'
            ? 'Choose a stronger password.'
            : 'We could not update your password. Request a new reset link and try again.',
        )
        return
      }

      router.replace('/dashboard')
      router.refresh()
    } catch {
      setFormError('Supabase Auth could not be reached. Request a new reset link and try again.')
    } finally {
      setPending(false)
    }
  }

  return (
    <>
      {!configured && <SupabaseSetupAlert />}
      {formError && (
        <Alert variant="destructive" aria-live="polite">
          <AlertDescription>{formError}</AlertDescription>
        </Alert>
      )}
      <form noValidate onSubmit={handleSubmit} className="flex flex-col gap-5">
        <PasswordField
          id="new-password"
          label="New password"
          value={password}
          onChange={(value) => {
            setPassword(value)
            setPasswordError(undefined)
          }}
          autoComplete="new-password"
          minLength={8}
          error={passwordError}
          disabled={!configured || pending}
        />
        <PasswordField
          id="confirm-new-password"
          label="Confirm new password"
          value={confirmation}
          onChange={(value) => {
            setConfirmation(value)
            setConfirmationError(undefined)
          }}
          autoComplete="new-password"
          minLength={8}
          error={confirmationError}
          disabled={!configured || pending}
        />
        <Button type="submit" className="w-full" disabled={!configured || pending}>
          {pending ? <LoaderCircle data-icon="inline-start" aria-hidden className="animate-spin" /> : <Save data-icon="inline-start" aria-hidden />}
          {pending ? 'Updating...' : 'Update password'}
        </Button>
      </form>
    </>
  )
}
