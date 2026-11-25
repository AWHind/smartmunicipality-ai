'use client'

import Link from 'next/link'
import { useState } from 'react'
import { Menu, X } from 'lucide-react'
import { Logo } from '@/components/brand/logo'

const LINKS = [
  { href: '#top', label: 'Home' },
  { href: '#solutions', label: 'Solutions' },
  { href: '#how-it-works', label: 'How It Works' },
  { href: '#technology', label: 'Technology' },
  { href: '#about', label: 'About' },
]

const CTA_CLASS = 'inline-flex h-10 items-center justify-center rounded-full bg-landing-emerald px-4 text-sm font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-landing-deep-emerald focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-landing-bright focus-visible:ring-offset-2'

export function Navbar() {
  const [open, setOpen] = useState(false)

  function closeMenu() {
    setOpen(false)
  }

  return (
    <header className="sticky top-0 z-50 border-b border-landing-forest/10 bg-landing-light-mint/95 backdrop-blur-xl">
      <nav aria-label="Primary" className="mx-auto flex h-[4.5rem] max-w-[1440px] items-center justify-between gap-4 px-5 sm:px-8 lg:px-12 xl:px-16">
        <Logo />
        <ul className="hidden items-center gap-7 text-[13px] font-medium text-landing-muted lg:flex">
          {LINKS.map((link) => (
            <li key={link.href}>
              <a href={link.href} className="rounded-sm transition-colors hover:text-landing-forest focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-landing-emerald">
                {link.label}
              </a>
            </li>
          ))}
        </ul>
        <div className="hidden items-center gap-2.5 lg:flex">
          <Link href="/login" className="rounded-full px-4 py-2.5 text-sm font-semibold text-landing-forest transition-colors hover:bg-landing-light-mint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-landing-emerald">Login</Link>
          <Link href="/sign-up" className={CTA_CLASS}>Get Started</Link>
        </div>
        <button
          type="button"
          className="inline-flex size-10 items-center justify-center rounded-full border border-landing-forest/10 text-landing-forest transition-colors hover:bg-landing-light-mint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-landing-emerald lg:hidden"
          aria-label={open ? 'Close navigation menu' : 'Open navigation menu'}
          aria-expanded={open}
          aria-controls="mobile-navigation"
          onClick={() => setOpen((current) => !current)}
        >
          {open ? <X className="size-5" aria-hidden /> : <Menu className="size-5" aria-hidden />}
        </button>
      </nav>
      <div id="mobile-navigation" className={`border-t border-landing-forest/10 bg-landing-light-mint px-5 pb-5 pt-2 lg:hidden ${open ? 'block' : 'hidden'}`}>
        <ul className="mx-auto flex max-w-[1440px] flex-col gap-1">
          {LINKS.map((link) => (
            <li key={link.href}>
              <a href={link.href} onClick={closeMenu} className="block rounded-lg px-3 py-3 text-sm font-medium text-landing-muted transition-colors hover:bg-landing-light-mint hover:text-landing-forest focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-landing-emerald">
                {link.label}
              </a>
            </li>
          ))}
          <li className="mt-2 grid grid-cols-2 gap-2 border-t border-landing-forest/10 pt-4">
            <Link href="/login" onClick={closeMenu} className="inline-flex h-11 items-center justify-center rounded-full border border-landing-forest/15 px-4 text-sm font-semibold text-landing-forest transition-colors hover:bg-landing-light-mint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-landing-emerald">Login</Link>
            <Link href="/sign-up" onClick={closeMenu} className={`${CTA_CLASS} h-11`}>Get Started</Link>
          </li>
        </ul>
      </div>
    </header>
  )
}
