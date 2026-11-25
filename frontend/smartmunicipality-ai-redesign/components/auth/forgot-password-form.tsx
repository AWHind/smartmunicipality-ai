'use client'

import { useState, type FormEvent } from 'react'
import { LoaderCircle, Mail } from 'lucide-react'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Field, FieldError, FieldGroup, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { SupabaseSetupAlert } from './supabase-setup-alert'
import { createClient } from '@/lib/supabase/client'
import { getAuthCallbackUrl } from '@/lib/supabase/auth-redirect'
import { isSupabaseConfigured } from '@/lib/supabase/config'

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

export function ForgotPasswordForm() {
  const configured = isSupabaseConfigured()
  const [email, setEmail] = useState('')
  const [emailError, setEmailError] = useState<string>()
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

    setEmailError(nextEmailError)
    setFormError(undefined)
    setSuccess(undefined)
    if (nextEmailError || !configured) return

    setPending(true)
    try {
      const { error } = await createClient().auth.resetPasswordForEmail(normalizedEmail, {
        redirectTo: getAuthCallbackUrl('/reset-password'),
      })

      if (error) {
        setFormError(
          error.status === 429
            ? 'Too many reset requests. Wait a little while and try again.'
            : 'We could not send a reset link. Check the address and try again.',
        )
        return
      }

      setSuccess('If an account is associated with this address, a password reset link will arrive shortly.')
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
            <FieldLabel htmlFor="recovery-email">Email address</FieldLabel>
            <Input
              id="recovery-email"
              type="email"
              value={email}
              onChange={(event) => {
                setEmail(event.target.value)
                setEmailError(undefined)
              }}
              autoComplete="email"
              aria-invalid={Boolean(emailError)}
              aria-describedby={emailError ? 'recovery-email-error' : undefined}
              disabled={!configured || pending}
              required
            />
            {emailError && <FieldError id="recovery-email-error">{emailError}</FieldError>}
          </Field>
        </FieldGroup>
        <Button type="submit" className="w-full" disabled={!configured || pending}>
          {pending ? <LoaderCircle data-icon="inline-start" aria-hidden className="animate-spin" /> : <Mail data-icon="inline-start" aria-hidden />}
          {pending ? 'Sending...' : 'Send reset link'}
        </Button>
      </form>
    </>
  )
}
