'use client'

import { useState } from 'react'
import { LogOut, LoaderCircle } from 'lucide-react'
import { useRouter } from 'next/navigation'
import { useSWRConfig } from 'swr'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { createClient } from '@/lib/supabase/client'

export function LogoutButton() {
  const router = useRouter()
  const { mutate } = useSWRConfig()
  const [pending, setPending] = useState(false)

  async function handleLogout() {
    if (pending) return
    setPending(true)

    try {
      const { error } = await createClient().auth.signOut()
      if (error) {
        toast.error('We could not sign you out. Please try again.')
        return
      }

      // Drop every cached API response of this user from memory (no revalidation).
      await mutate(() => true, undefined, { revalidate: false })

      router.replace('/')
      router.refresh()
    } catch {
      toast.error('Supabase Auth could not be reached. Please try again.')
    } finally {
      setPending(false)
    }
  }

  return (
    <Button type="button" variant="outline" size="sm" onClick={handleLogout} disabled={pending}>
      {pending ? <LoaderCircle data-icon="inline-start" aria-hidden className="animate-spin" /> : <LogOut data-icon="inline-start" aria-hidden />}
      {pending ? 'Signing out...' : 'Log out'}
    </Button>
  )
}
