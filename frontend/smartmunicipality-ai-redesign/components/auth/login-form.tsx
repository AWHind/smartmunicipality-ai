'use client'

import { useState, type FormEvent } from 'react'
import Link from 'next/link'
import { LoaderCircle, LogIn } from 'lucide-react'
import { useRouter } from 'next/navigation'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Field, FieldError, FieldGroup, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { PasswordField } from './password-field'
import { SupabaseSetupAlert } from './supabase-setup-alert'
import { createClient } from '@/lib/supabase/client'
import { getSignInErrorMessage } from '@/lib/supabase/auth-errors'
import { getSafeAuthRedirectPath } from '@/lib/supabase/auth-redirect'
import { isSupabaseConfigured } from '@/lib/supabase/config'

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

export function LoginForm({ nextPath }: { nextPath: string }) {
  const router = useRouter()
  const configured = isSupabaseConfigured()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [emailError, setEmailError] = useState<string>()
  const [passwordError, setPasswordError] = useState<string>()
  const [formError, setFormError] = useState<string>()
  const [pending, setPending] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const normalizedEmail = email.trim()
    const nextEmailError = !normalizedEmail
      ? 'Enter your email address.'
      : !EMAIL_PATTERN.test(normalizedEmail)
        ? 'Enter a valid email address.'
        : undefined
    const nextPasswordError = password ? undefined : 'Enter your password.'

    setEmailError(nextEmailError)
    setPasswordError(nextPasswordError)
    setFormError(undefined)
    if (nextEmailError || nextPasswordError || !configured) return

    setPending(true)
    try {
      const { error } = await createClient().auth.signInWithPassword({
        email: normalizedEmail,
        password,
      })

      if (error) {
        setFormError(getSignInErrorMessage(error))
        return
      }

      router.replace(getSafeAuthRedirectPath(nextPath))
      router.refresh()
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
      <form noValidate onSubmit={handleSubmit} className="flex flex-col gap-5">
        <FieldGroup>
          <Field data-invalid={Boolean(emailError)}>
            <FieldLabel htmlFor="login-email">Email address</FieldLabel>
            <Input
              id="login-email"
              type="email"
              value={email}
              onChange={(event) => {
                setEmail(event.target.value)
                setEmailError(undefined)
              }}
              autoComplete="email"
              aria-invalid={Boolean(emailError)}
              aria-describedby={emailError ? 'login-email-error' : undefined}
              disabled={!configured || pending}
              required
            />
            {emailError && <FieldError id="login-email-error">{emailError}</FieldError>}
          </Field>
          <PasswordField
            id="login-password"
            label="Password"
            value={password}
            onChange={(value) => {
              setPassword(value)
              setPasswordError(undefined)
            }}
            autoComplete="current-password"
            error={passwordError}
            disabled={!configured || pending}
          />
        </FieldGroup>
        <div className="flex justify-end">
          <Link href="/forgot-password" className="text-sm font-medium text-primary underline-offset-4 hover:underline">
            Forgot password?
          </Link>
        </div>
        <Button type="submit" className="w-full" disabled={!configured || pending}>
          {pending ? <LoaderCircle data-icon="inline-start" aria-hidden className="animate-spin" /> : <LogIn data-icon="inline-start" aria-hidden />}
          {pending ? 'Signing in...' : 'Sign in'}
        </Button>
      </form>
    </>
  )
}
