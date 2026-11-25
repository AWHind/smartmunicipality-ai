'use client'

import { useState } from 'react'
import Link from 'next/link'
import { useSWRConfig } from 'swr'
import { toast } from 'sonner'
import { Info, Users } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Spinner } from '@/components/ui/spinner'
import { NativeSelect } from '@/components/shared/native-select'
import { formatDate } from '@/components/anomalies/anomalies-table'
import { useApiStatus } from '@/hooks/use-api-status'
import { useTeams } from '@/hooks/use-inspections'
import { describeApiError, teamsApi } from '@/lib/api/client'
import type { InspectionDetail } from '@/lib/api/types'
import { INSPECTIONS_CACHE_KEY } from '@/lib/inspections-cache'

const UNASSIGNED = 'none'

/**
 * Assignment of one inspection to one of the user's own teams (backend schema v4). Changing or
 * removing the team closes the current assignment; the backend keeps the whole history.
 */
export function AssignmentPanel({ detail }: { detail: InspectionDetail }) {
  const { health } = useApiStatus()
  const available = health?.features?.teams === true
  const teams = useTeams(available)
  const { mutate } = useSWRConfig()
  const current = detail.assignment ?? null
  const [teamId, setTeamId] = useState<string>(current ? String(current.team_id) : UNASSIGNED)
  const [note, setNote] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  if (!available) {
    return (
      <section className="flex flex-col gap-2" aria-label="Team assignment">
        <h3 className="text-sm font-medium">Team assignment</h3>
        <p className="flex items-start gap-2 text-xs text-muted-foreground" data-testid="teams-unavailable">
          <Info className="mt-0.5 size-3.5 shrink-0" aria-hidden />
          {health
            ? `Team assignment needs database schema 4 (current: ${health.schema_version ?? 'unknown'}). The migration has not been applied yet; until then, use the “Assigned” status and the notes.`
            : 'Checking whether team assignment is available…'}
        </p>
      </section>
    )
  }

  const active = teams.data?.items ?? []
  const selected = teamId === UNASSIGNED ? null : Number(teamId)
  const dirty = selected !== (current?.team_id ?? null)

  async function save() {
    if (!dirty || saving) return
    setSaving(true)
    setError(null)
    try {
      const state = await teamsApi.assign(detail.id, selected, note.trim() || undefined)
      setNote('')
      await mutate((key) => Array.isArray(key) && key[0] === INSPECTIONS_CACHE_KEY)
      toast.success(state.current ? `Assigned to ${state.current.team_name}` : 'Assignment removed')
    } catch (e) {
      setError(describeApiError(e))
    } finally {
      setSaving(false)
    }
  }

  return (
    <section className="flex flex-col gap-3" aria-label="Team assignment">
      <h3 className="flex items-center gap-2 text-sm font-medium">
        <Users className="size-4" aria-hidden /> Team assignment
      </h3>
      {current ? (
        <p className="text-xs text-muted-foreground" data-testid="current-assignment">
          Assigned to <span className="font-medium text-foreground">{current.team_name}</span> since{' '}
          {formatDate(current.assigned_at)} UTC
        </p>
      ) : (
        <p className="text-xs text-muted-foreground">Not assigned to a team.</p>
      )}
      {teams.error ? (
        <p role="alert" className="text-sm text-destructive">
          {describeApiError(teams.error)}
        </p>
      ) : teams.isLoading ? (
        <Spinner />
      ) : active.length === 0 && !current ? (
        <p className="text-xs text-muted-foreground">
          You have no team yet.{' '}
          <Link href="/dashboard/settings" className="underline">
            Create one in Settings
          </Link>
          .
        </p>
      ) : (
        <>
          <NativeSelect
            label="Team"
            hideLabel={false}
            value={teamId}
            onChange={setTeamId}
            options={[
              { value: UNASSIGNED, label: 'No team' },
              ...active.map((t) => ({ value: String(t.id), label: t.name })),
              ...(current && !active.some((t) => t.id === current.team_id)
                ? [{ value: String(current.team_id), label: `${current.team_name} (inactive)` }]
                : []),
            ]}
          />
          {selected !== null && dirty && (
            <label className="flex flex-col gap-1 text-xs text-muted-foreground">
              Note for the team (optional)
              <Input value={note} onChange={(e) => setNote(e.target.value)} maxLength={1000} aria-label="Assignment note" />
            </label>
          )}
          {error && (
            <p role="alert" className="text-sm text-destructive">
              {error}
            </p>
          )}
          <Button variant="outline" onClick={() => void save()} disabled={!dirty || saving} className="w-fit">
            {saving && <Spinner data-icon="inline-start" />}
            {selected === null ? 'Remove assignment' : 'Assign team'}
          </Button>
          <p className="text-xs text-muted-foreground">
            Assigning sets the status to “Assigned” (unless already resolved). Previous assignments stay in the history.
          </p>
        </>
      )}
    </section>
  )
}
