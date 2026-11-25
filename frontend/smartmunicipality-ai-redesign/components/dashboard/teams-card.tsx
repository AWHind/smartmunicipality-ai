'use client'

import { useState } from 'react'
import { useSWRConfig } from 'swr'
import { toast } from 'sonner'
import { Plus, Users } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { Spinner } from '@/components/ui/spinner'
import { useApiStatus } from '@/hooks/use-api-status'
import { useTeams } from '@/hooks/use-inspections'
import { describeApiError, teamsApi } from '@/lib/api/client'
import type { Team } from '@/lib/api/types'
import { INSPECTIONS_CACHE_KEY } from '@/lib/inspections-cache'

export const TEAM_NAME_MIN = 2
export const TEAM_NAME_MAX = 80

/** Same rule as the backend (backend/app/teams.py): whitespace collapsed, 2–80 chars, no control chars or < >. */
export function validateTeamName(raw: string): string | null {
  const name = raw.split(/\s+/).filter(Boolean).join(' ')
  if (name.length < TEAM_NAME_MIN) return `Use at least ${TEAM_NAME_MIN} characters.`
  if (name.length > TEAM_NAME_MAX) return `Use at most ${TEAM_NAME_MAX} characters.`
  if (/[\u0000-\u001f\u007f<>]/.test(name)) return 'Control characters and < > are not allowed.'
  return null
}

function TeamRow({ team, onChanged }: { team: Team; onChanged: () => Promise<unknown> }) {
  const [editing, setEditing] = useState(false)
  const [name, setName] = useState(team.name)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function run(update: { name?: string; active?: boolean }, done: string) {
    setBusy(true)
    setError(null)
    try {
      await teamsApi.update(team.id, update)
      await onChanged()
      setEditing(false)
      toast.success(done)
    } catch (e) {
      setError(describeApiError(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <li className="flex flex-col gap-2 rounded-lg border border-border p-3" data-testid="team-row">
      <div className="flex flex-wrap items-center gap-2">
        {editing ? (
          <form
            className="flex flex-1 gap-2"
            onSubmit={(e) => {
              e.preventDefault()
              const problem = validateTeamName(name)
              if (problem) return setError(problem)
              void run({ name }, 'Team renamed')
            }}
          >
            <Input value={name} onChange={(e) => setName(e.target.value)} aria-label={`New name for ${team.name}`} maxLength={TEAM_NAME_MAX + 20} />
            <Button type="submit" size="sm" disabled={busy}>
              Save
            </Button>
            <Button type="button" size="sm" variant="ghost" onClick={() => setEditing(false)}>
              Cancel
            </Button>
          </form>
        ) : (
          <>
            <span className="font-medium">{team.name}</span>
            {!team.active && <Badge variant="secondary">Inactive</Badge>}
            <span className="text-xs text-muted-foreground">
              {team.open_assignments} open assignment{team.open_assignments === 1 ? '' : 's'}
            </span>
            <div className="ml-auto flex gap-1">
              <Button size="sm" variant="ghost" onClick={() => setEditing(true)} disabled={busy}>
                Rename
              </Button>
              <Button
                size="sm"
                variant="ghost"
                disabled={busy}
                onClick={() => void run({ active: !team.active }, team.active ? 'Team deactivated' : 'Team reactivated')}
              >
                {team.active ? 'Deactivate' : 'Reactivate'}
              </Button>
            </div>
          </>
        )}
      </div>
      {error && (
        <p role="alert" className="text-xs text-destructive">
          {error}
        </p>
      )}
    </li>
  )
}

/** The user's own intervention teams. Nothing is predefined: every team is created here. */
export function TeamsCard() {
  const { health } = useApiStatus()
  const available = health?.features?.teams === true
  const teams = useTeams(available, true)
  const { mutate } = useSWRConfig()
  const [name, setName] = useState('')
  const [creating, setCreating] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const refresh = () => mutate((key) => Array.isArray(key) && key[0] === INSPECTIONS_CACHE_KEY)

  async function create() {
    const problem = validateTeamName(name)
    setError(problem)
    if (problem || creating) return
    setCreating(true)
    try {
      const team = await teamsApi.create(name)
      setName('')
      await refresh()
      toast.success(`Team “${team.name}” created`)
    } catch (e) {
      setError(describeApiError(e))
    } finally {
      setCreating(false)
    }
  }

  return (
    <Card data-testid="teams-card">
      <CardHeader className="flex-row items-start gap-4">
        <span className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-secondary text-brand-dark">
          <Users aria-hidden className="size-5" />
        </span>
        <div className="flex min-w-0 flex-1 flex-col gap-1">
          <CardTitle>Intervention teams</CardTitle>
          <CardDescription>
            Teams you create to assign inspections to. Deactivating a team keeps its assignment history.
          </CardDescription>
        </div>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        {!health ? (
          <Skeleton className="h-10 w-full" />
        ) : !available ? (
          <p className="text-sm text-muted-foreground" data-testid="teams-unavailable">
            Not available: team management needs database schema 4 (current: {health.schema_version ?? 'unknown'}). The
            additive migration exists but must be applied by an administrator (
            <code className="font-mono text-xs">python -m backend.app.migrate apply</code>, automatic backup first).
          </p>
        ) : (
          <>
            <form
              className="flex flex-col gap-2 sm:flex-row"
              onSubmit={(e) => {
                e.preventDefault()
                void create()
              }}
            >
              <Input
                value={name}
                onChange={(e) => {
                  setName(e.target.value)
                  setError(null)
                }}
                placeholder="New team name"
                aria-label="New team name"
                maxLength={TEAM_NAME_MAX + 20}
              />
              <Button type="submit" disabled={creating || !name.trim()}>
                {creating ? <Spinner data-icon="inline-start" /> : <Plus data-icon="inline-start" aria-hidden />}
                Add team
              </Button>
            </form>
            {error && (
              <p role="alert" className="text-xs text-destructive">
                {error}
              </p>
            )}
            {teams.error ? (
              <p role="alert" className="text-sm text-destructive">
                {describeApiError(teams.error)}
              </p>
            ) : teams.isLoading || !teams.data ? (
              <Skeleton className="h-16 w-full" />
            ) : teams.data.items.length === 0 ? (
              <p className="text-sm text-muted-foreground">No team yet.</p>
            ) : (
              <ul className="flex flex-col gap-2">
                {teams.data.items.map((t) => (
                  <TeamRow key={`${t.id}-${t.updated_at}`} team={t} onChanged={refresh} />
                ))}
              </ul>
            )}
          </>
        )}
      </CardContent>
    </Card>
  )
}
