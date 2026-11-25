'use client'

import { useEffect, useState } from 'react'
import Link from 'next/link'
import { Save, UserRound } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { Spinner } from '@/components/ui/spinner'
import { createClient } from '@/lib/supabase/client'
import { isSupabaseConfigured } from '@/lib/supabase/config'

type Profile = {
  email: string | null
  id: string
  displayName: string
  provider: string | null
  lastSignIn: string | null
  createdAt: string | null
}

export const DISPLAY_NAME_MIN = 2
export const DISPLAY_NAME_MAX = 60

/** Validation of the display name (trimmed). Returns an error message, or null when valid. */
export function validateDisplayName(raw: string): string | null {
  const name = raw.trim()
  if (name.length < DISPLAY_NAME_MIN) return `Use at least ${DISPLAY_NAME_MIN} characters.`
  if (name.length > DISPLAY_NAME_MAX) return `Use at most ${DISPLAY_NAME_MAX} characters.`
  if (/[\u0000-\u001f\u007f<>]/.test(name)) return 'Control characters and < > are not allowed.'
  return null
}

function displayNameOf(meta: Record<string, unknown> | undefined) {
  const v = meta?.display_name ?? meta?.full_name ?? meta?.name
  return typeof v === 'string' ? v : ''
}

/**
 * Signed-in Supabase account. The display name is saved in the user's Supabase metadata
 * (auth.updateUser) and confirmed only after Supabase answers; e-mail and password are changed
 * through Supabase's own confirmation flows.
 */
export function ProfileCard({ localMode }: { localMode: boolean }) {
  const enabled = !localMode && isSupabaseConfigured()
  const [state, setState] = useState<{ loading: boolean; profile: Profile | null; error: boolean }>({
    loading: enabled,
    profile: null,
    error: false,
  })
  const [name, setName] = useState('')
  const [saving, setSaving] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)

  useEffect(() => {
    if (!enabled) return
    let active = true
    createClient()
      .auth.getUser()
      .then(({ data, error }) => {
        if (!active) return
        const u = data.user
        const profile = u
          ? {
              email: u.email ?? null,
              id: u.id,
              displayName: displayNameOf(u.user_metadata),
              provider: (u.app_metadata?.provider as string | undefined) ?? null,
              lastSignIn: u.last_sign_in_at ?? null,
              createdAt: u.created_at ?? null,
            }
          : null
        setState({ loading: false, error: Boolean(error) || !u, profile })
        setName(profile?.displayName ?? '')
      })
      .catch(() => active && setState({ loading: false, profile: null, error: true }))
    return () => {
      active = false
    }
  }, [enabled])

  async function save() {
    const problem = validateDisplayName(name)
    setFormError(problem)
    if (problem || saving || !state.profile) return
    const displayName = name.trim()
    setSaving(true)
    try {
      const { data, error } = await createClient().auth.updateUser({ data: { display_name: displayName } })
      if (error || !data.user) throw error ?? new Error('no user returned')
      const saved = displayNameOf(data.user.user_metadata)
      setState((s) => (s.profile ? { ...s, profile: { ...s.profile, displayName: saved } } : s))
      setName(saved)
      toast.success('Display name updated')
    } catch {
      setFormError('Supabase could not save the display name. Check your connection and try again.')
    } finally {
      setSaving(false)
    }
  }

  const p = state.profile
  const rows: [string, string][] = p
    ? [
        ['Email', p.email ?? '–'],
        ['User ID', p.id],
        ['Sign-in method', p.provider ?? '–'],
        ['Last sign-in', p.lastSignIn ? new Date(p.lastSignIn).toLocaleString('en-GB') : '–'],
        ['Account created', p.createdAt ? new Date(p.createdAt).toLocaleDateString('en-GB') : '–'],
      ]
    : []
  const unchanged = p !== null && name.trim() === p.displayName

  return (
    <Card data-testid="profile-card">
      <CardHeader className="flex-row items-start gap-4">
        <span className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-secondary text-brand-dark">
          <UserRound aria-hidden className="size-5" />
        </span>
        <div className="flex min-w-0 flex-1 flex-col gap-1">
          <CardTitle>Account</CardTitle>
          <CardDescription>
            {localMode
              ? 'Local mode (AUTH_MODE=local, development only): no user account, nothing to edit.'
              : 'Your Supabase account. Inspections, statistics and the map only ever show data you created.'}
          </CardDescription>
        </div>
      </CardHeader>
      {!localMode && (
        <CardContent className="flex flex-col gap-4">
          {state.loading ? (
            <Skeleton className="h-24 w-full" />
          ) : state.error || !p ? (
            <p role="alert" className="text-sm text-destructive">
              Could not read the signed-in account. Try signing in again.
            </p>
          ) : (
            <>
              <form
                className="flex flex-col gap-2"
                onSubmit={(e) => {
                  e.preventDefault()
                  void save()
                }}
              >
                <label htmlFor="display-name" className="text-sm font-medium">
                  Display name
                </label>
                <div className="flex flex-col gap-2 sm:flex-row">
                  <Input
                    id="display-name"
                    value={name}
                    maxLength={DISPLAY_NAME_MAX + 20}
                    onChange={(e) => {
                      setName(e.target.value)
                      setFormError(null)
                    }}
                    aria-invalid={Boolean(formError)}
                    aria-describedby={formError ? 'display-name-error' : undefined}
                    placeholder="How your name appears in the app"
                  />
                  <Button type="submit" disabled={saving || unchanged} className="sm:w-auto">
                    {saving ? <Spinner data-icon="inline-start" /> : <Save data-icon="inline-start" aria-hidden />}
                    {saving ? 'Saving…' : 'Save'}
                  </Button>
                </div>
                {formError && (
                  <p id="display-name-error" role="alert" className="text-xs text-destructive">
                    {formError}
                  </p>
                )}
              </form>
              <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-1.5 text-sm">
                {rows.map(([k, v]) => (
                  <div key={k} className="contents">
                    <dt className="text-muted-foreground">{k}</dt>
                    <dd className="min-w-0 truncate font-mono text-xs leading-5" title={v}>
                      {v}
                    </dd>
                  </div>
                ))}
              </dl>
            </>
          )}
          <p className="text-xs text-muted-foreground">
            E-mail and password changes go through Supabase confirmation flows.{' '}
            <Link href="/forgot-password" className="underline">
              Change your password
            </Link>
          </p>
        </CardContent>
      )}
    </Card>
  )
}
