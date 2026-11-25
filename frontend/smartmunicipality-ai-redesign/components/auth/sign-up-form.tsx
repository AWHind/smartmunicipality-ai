'use client'

import { useState, type FormEvent } from 'react'
import Link from 'next/link'
import { LoaderCircle, UserPlus } from 'lucide-react'
import { useRouter } from 'next/navigation'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Field, FieldError, FieldGroup, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { PasswordField } from './password-field'
import { SupabaseSetupAlert } from './supabase-setup-alert'
import { createClient } from '@/lib/supabase/client'
import { getSignUpErrorMessage } from '@/lib/supabase/auth-errors'
import { getAuthCallbackUrl } from '@/lib/supabase/auth-redirect'
import { isSupabaseConfigured } from '@/lib/supabase/config'

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

export function SignUpForm() {
  const router = useRouter()
  const configured = isSupabaseConfigured()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmation, setConfirmation] = useState('')
  const [emailError, setEmailError] = useState<string>()
  const [passwordError, setPasswordError] = useState<string>()
  const [confirmationError, setConfirmationError] = useState<string>()
  const [formError, setFormError] = useState<string>()
  const [success, setSuccess] = useState<string>()
  const [pending, setPending] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const normalizedEmail = email.trim()
    const nextEmailError = !normalizedEmail
      ? 'Enter your email address.'
      : !EMAIL_PATTERN.test(normalizedEmail)
        ? 'Enter a valid email address.'
        : undefined
    const nextPasswordError = !password
      ? 'Create a password.'
      : password.length < 8
        ? 'Use at least 8 characters.'
        : undefined
    const nextConfirmationError = !confirmation
      ? 'Confirm your password.'
      : confirmation !== password
        ? 'Passwords do not match.'
        : undefined

    setEmailError(nextEmailError)
    setPasswordError(nextPasswordError)
    setConfirmationError(nextConfirmationError)
    setFormError(undefined)
    setSuccess(undefined)
    if (nextEmailError || nextPasswordError || nextConfirmationError || !configured) return

    setPending(true)
    try {
      const { data, error } = await createClient().auth.signUp({
        email: normalizedEmail,
        password,
        options: {
          emailRedirectTo: getAuthCallbackUrl('/dashboard'),
        },
      })

      if (error) {
        setFormError(getSignUpErrorMessage(error))
        return
      }

      if (data.session) {
        router.replace('/dashboard')
        router.refresh()
        return
      }

      setSuccess('If this address can be registered, a confirmation link will be sent. Follow it to finish creating your account.')
    } catch {
      setFormError('Supabase Auth could not be reached. Please try again.')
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
      {success && (
        <Alert aria-live="polite">
          <AlertDescription>{success}</AlertDescription>
        </Alert>
      )}
      <form noValidate onSubmit={handleSubmit} className="flex flex-col gap-5">
        <FieldGroup>
          <Field data-invalid={Boolean(emailError)}>
            <FieldLabel htmlFor="signup-email">Email address</FieldLabel>
            <Input
              id="signup-email"
              type="email"
              value={email}
              onChange={(event) => {
                setEmail(event.target.value)
                setEmailError(undefined)
              }}
              autoComplete="email"
              aria-invalid={Boolean(emailError)}
              aria-describedby={emailError ? 'signup-email-error' : undefined}
              disabled={!configured || pending}
              required
            />
            {emailError && <FieldError id="signup-email-error">{emailError}</FieldError>}
          </Field>
          <PasswordField
            id="signup-password"
            label="Password"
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
            id="signup-confirmation"
            label="Confirm password"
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
        </FieldGroup>
        <p className="text-xs leading-relaxed text-muted-foreground">
          You will need to confirm your email before signing in.
        </p>
        <Button type="submit" className="w-full" disabled={!configured || pending}>
          {pending ? <LoaderCircle data-icon="inline-start" aria-hidden className="animate-spin" /> : <UserPlus data-icon="inline-start" aria-hidden />}
          {pending ? 'Creating account...' : 'Create account'}
        </Button>
        <p className="text-center text-sm text-muted-foreground">
          Already registered?{' '}
          <Link href="/login" className="font-medium text-primary underline-offset-4 hover:underline">
            Sign in
          </Link>
        </p>
      </form>
    </>
  )
}
