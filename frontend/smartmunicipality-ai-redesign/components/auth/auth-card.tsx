import type { ReactNode } from 'react'
import Link from 'next/link'
import { Logo } from '@/components/brand/logo'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'

export function AuthCard({
  title,
  description,
  children,
}: {
  title: string
  description: string
  children: ReactNode
}) {
  return (
    <main className="auth-shell flex min-h-svh flex-col bg-background px-4 py-6">
      <header className="mx-auto flex w-full max-w-6xl items-center justify-between">
        <Logo href="/" />
        <Link href="/" className="text-sm text-muted-foreground hover:text-foreground">
          Back to home
        </Link>
      </header>
      <div className="flex flex-1 items-center justify-center py-12">
        <Card className="w-full max-w-md">
          <CardHeader className="items-center text-center">
            <CardTitle className="text-2xl">{title}</CardTitle>
            <CardDescription>{description}</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-5">{children}</CardContent>
        </Card>
      </div>
      <p className="pb-2 text-center text-xs text-muted-foreground">
        SmartMunicipality AI · Urban intelligence for resilient cities
      </p>
    </main>
  )
}
