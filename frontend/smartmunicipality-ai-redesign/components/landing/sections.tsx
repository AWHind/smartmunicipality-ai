import Link from 'next/link'
import { ArrowRight, BarChart3, ClipboardList, Cpu, MapPinned, ScanLine, Server, ShieldCheck, Sparkles } from 'lucide-react'
import { Logo } from '@/components/brand/logo'
import { DroneLayer } from './drone-fleet/drone-layer'

const STEPS = [
  { title: 'Data Collection', body: 'Collect urban imagery and infrastructure information from field teams.', icon: ScanLine },
  { title: 'AI Analysis', body: 'Send road photos to the FastAPI service running the R1 segmentation model (ONNX).', icon: Cpu },
  { title: 'Problem Detection', body: 'Review segmented cracks and potholes with confidence and contours; set severity manually.', icon: MapPinned },
  { title: 'Smart Decisions', body: 'Track review and intervention status, trends and exports from your saved inspections.', icon: ClipboardList },
]

export function HowItWorks() {
  return (
    <section id="how-it-works" aria-labelledby="workflow-title" className="relative isolate scroll-mt-20 bg-landing-light-mint">
      <DroneLayer section="workflow" />
      <div className="mx-auto flex max-w-[1440px] flex-col gap-12 px-5 py-20 sm:px-8 sm:py-24 lg:px-12 xl:px-16">
        <div className="flex max-w-2xl flex-col gap-4">
          <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.18em] text-landing-emerald">A clear path to action</p>
          <h2 id="workflow-title" className="text-balance text-3xl font-semibold tracking-[-0.04em] text-landing-ink sm:text-4xl lg:text-[2.75rem]">From Urban Data to Intelligent Decisions</h2>
          <p className="max-w-xl text-base leading-7 text-landing-muted">A practical workflow connects field imagery to a clearer view of city operations.</p>
        </div>
        <ol className="relative grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="pointer-events-none absolute left-[12%] right-[12%] top-7 hidden border-t border-dashed border-landing-emerald/30 lg:block" aria-hidden />
          {STEPS.map(({ icon: Icon, title, body }, index) => (
            <li key={title} className="relative flex flex-col gap-5 rounded-2xl border border-landing-forest/10 bg-white p-6 shadow-[0_12px_35px_-28px_rgba(16,30,45,.3)] transition-transform duration-300 hover:-translate-y-1 sm:p-7">
              <div className="flex items-center justify-between">
                <span className="relative z-10 flex size-14 items-center justify-center rounded-2xl border border-landing-emerald/10 bg-white text-landing-deep-emerald shadow-sm"><Icon className="size-5" aria-hidden /></span>
                <span className="font-mono text-xs tracking-[0.16em] text-landing-muted">0{index + 1}</span>
              </div>
              <div><h3 className="mb-2 text-base font-semibold text-landing-ink sm:text-lg">{title}</h3><p className="text-sm leading-6 text-landing-muted">{body}</p></div>
            </li>
          ))}
        </ol>
      </div>
    </section>
  )
}

const STACK = [
  { icon: Server, label: 'Inference API', value: 'Typed FastAPI client for health, metadata, prediction and annotated results.' },
  { icon: MapPinned, label: 'Geospatial mapping', value: 'React Leaflet maps with OpenStreetMap tiles and mapped anomaly markers.' },
  { icon: BarChart3, label: 'Operational analytics', value: 'Recharts visualizations for category mix, trends and resolution activity.' },
  { icon: ShieldCheck, label: 'Authentication', value: 'Supabase Auth handles real sign-in and session management.' },
]

export function Technology() {
  return (
    <section id="technology" aria-labelledby="technology-title" className="relative isolate scroll-mt-20 bg-white">
      <DroneLayer section="technology" />
      <div className="mx-auto grid max-w-[1440px] gap-12 px-5 py-20 sm:px-8 sm:py-24 lg:grid-cols-[0.8fr_1.2fr] lg:items-center lg:px-12 xl:px-16">
        <div className="flex flex-col gap-4">
          <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.18em] text-landing-emerald">Technology</p>
          <h2 id="technology-title" className="text-balance text-3xl font-semibold tracking-[-0.04em] text-landing-ink sm:text-4xl lg:text-[2.75rem]">Powered by Intelligent Technology</h2>
          <p className="max-w-xl text-base leading-7 text-landing-muted">The existing stack connects image inference, geospatial context, operational charts and secure access through libraries already wired into the project.</p>
        </div>
        <dl className="grid gap-3 sm:grid-cols-2">
          {STACK.map(({ icon: Icon, label, value }) => (
            <div key={label} className="flex min-h-[176px] flex-col gap-4 rounded-2xl border border-landing-forest/10 bg-landing-light-mint/70 p-6 transition-colors hover:bg-landing-soft-mint/60">
              <span className="flex size-10 items-center justify-center rounded-xl bg-white text-landing-deep-emerald shadow-sm"><Icon className="size-5" aria-hidden /></span>
              <div><dt className="mb-2 text-sm font-semibold text-landing-ink">{label}</dt><dd className="text-sm leading-6 text-landing-muted">{value}</dd></div>
            </div>
          ))}
        </dl>
      </div>
    </section>
  )
}

export function FinalCta() {
  return (
    <section id="get-started" aria-labelledby="cta-title" className="relative isolate scroll-mt-20 bg-landing-deep-emerald">
      <DroneLayer section="cta" />
      <div className="relative isolate mx-auto flex max-w-[1440px] flex-col items-center gap-6 overflow-hidden px-5 py-20 text-center text-white sm:px-8 sm:py-24 lg:px-12">
        <div className="pointer-events-none absolute -right-24 -top-56 -z-10 size-[30rem] rounded-full border border-white/[0.08]" aria-hidden />
        <div className="pointer-events-none absolute -right-12 -top-44 -z-10 size-[26rem] rounded-full border border-white/[0.06]" aria-hidden />
        <span className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/[0.06] px-3 py-1.5 font-mono text-[9px] font-semibold uppercase tracking-[0.16em] text-landing-soft-mint"><Sparkles className="size-3.5 text-landing-bright" aria-hidden /> Move from insight to action</span>
        <h2 id="cta-title" className="max-w-3xl text-balance text-3xl font-semibold tracking-[-0.045em] sm:text-4xl lg:text-5xl">Ready to Build a Smarter City?</h2>
        <p className="max-w-2xl text-base leading-7 text-white/70 sm:text-lg">Discover how artificial intelligence can transform urban management and create more sustainable cities.</p>
        <div className="flex flex-wrap justify-center gap-3 pt-2">
          <Link href="/dashboard" className="group inline-flex h-12 items-center justify-center gap-2 rounded-full bg-landing-bright px-6 text-sm font-semibold text-landing-forest transition-all duration-200 hover:-translate-y-0.5 hover:bg-landing-soft-mint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white focus-visible:ring-offset-2 focus-visible:ring-offset-landing-deep-emerald">
            Explore SmartMunicipality AI <ArrowRight className="size-4 transition-transform group-hover:translate-x-0.5" aria-hidden />
          </Link>
        </div>
      </div>
    </section>
  )
}

const FOOTER_GROUPS = [
  { title: 'Platform', links: [{ label: 'About', href: '#about' }, { label: 'How it works', href: '#how-it-works' }, { label: 'Technology', href: '#technology' }] },
  { title: 'Solutions', links: [{ label: 'Road damage', href: '/dashboard/road-damage' }, { label: 'Waste management', href: '/dashboard/waste' }, { label: 'City map', href: '/dashboard/map' }, { label: 'Analytics', href: '/dashboard/analytics' }] },
  { title: 'Account', links: [{ label: 'Login', href: '/login' }, { label: 'Get started', href: '/sign-up' }, { label: 'Dashboard', href: '/dashboard' }] },
]

export function Footer() {
  return (
    <footer className="border-t border-landing-forest/10 bg-white text-landing-ink">
      <div className="mx-auto max-w-[1440px] px-5 py-14 sm:px-8 lg:px-12 xl:px-16">
        <div className="grid gap-10 border-b border-landing-forest/10 pb-10 md:grid-cols-[1.4fr_1fr_1fr_1fr]">
          <div className="flex flex-col items-start gap-4">
            <Logo />
            <p className="max-w-xs text-sm leading-6 text-landing-muted">A unified workspace for reviewing urban imagery, mapped detections and operational trends.</p>
          </div>
          {FOOTER_GROUPS.map((group) => (
            <div key={group.title}>
              <h3 className="mb-4 font-mono text-[10px] font-semibold uppercase tracking-[0.16em] text-landing-emerald">{group.title}</h3>
              <ul className="flex flex-col gap-3">
                {group.links.map((link) => (
                  <li key={link.href}><Link href={link.href} className="text-sm text-landing-muted transition-colors hover:text-landing-forest focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-landing-emerald">{link.label}</Link></li>
                ))}
              </ul>
            </div>
          ))}
        </div>
        <div className="flex flex-col gap-3 pt-6 text-xs text-landing-muted sm:flex-row sm:items-center sm:justify-between">
          <p>© 2026 SmartMunicipality AI</p>
          <p>Illustrative showcase values are sample data.</p>
        </div>
      </div>
    </footer>
  )
}
