import Link from 'next/link'
import { ArrowUpRight, BarChart3, Cpu, ListChecks, MapPinned, ScanSearch, Trash2 } from 'lucide-react'
import { DroneLayer } from './drone-fleet/drone-layer'

/* Verifiable facts about the served model and the features that work today. No live or
   synthetic municipal figures are shown on this public page. */
const MODEL_FACTS = [
  { label: 'Segmentation model', value: 'U-Net · ResNet-34', icon: Cpu },
  { label: 'Classes', value: 'Crack · Pothole', icon: ScanSearch },
  { label: 'Validation mIoU (fg)', value: '0.54', icon: BarChart3 },
  { label: 'Serving', value: 'ONNX Runtime CPU', icon: Cpu },
]

const FEATURES = [
  {
    title: 'Road damage segmentation',
    body: 'Upload a road photo: regions, contours, boxes, confidence and pixel statistics, saved to your account.',
    status: 'Available',
    href: '/dashboard/road-damage',
  },
  {
    title: 'Review & interventions',
    body: 'Confirm or reject model regions, set a manual severity and track the intervention status with notes.',
    status: 'Available',
    href: '/dashboard/anomalies',
  },
  {
    title: 'Dashboard, analytics & history',
    body: 'Indicators, trends and CSV exports computed only from your own saved inspections.',
    status: 'Available',
    href: '/dashboard/analytics',
  },
  {
    title: 'Inspection map',
    body: 'Shows inspections whose photo carries GPS EXIF data, when you choose to save it. No location is estimated.',
    status: 'Available',
    href: '/dashboard/map',
  },
  {
    title: 'Urban waste detection',
    body: 'No waste model is served yet: the page states it clearly and runs no analysis.',
    status: 'Not available',
    href: '/dashboard/waste',
  },
]

export function PlatformShowcase() {
  return (
    <section id="about" aria-labelledby="showcase-title" className="relative isolate scroll-mt-20 bg-landing-light-mint py-20 sm:py-24">
      <DroneLayer section="showcase" />
      <div className="mx-auto flex max-w-[1440px] flex-col gap-10 px-5 sm:px-8 lg:gap-12 lg:px-12 xl:px-16">
        <div className="grid gap-5 lg:grid-cols-[0.8fr_1.2fr] lg:items-end">
          <div className="flex flex-col gap-4">
            <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.18em] text-landing-emerald">Inside the platform</p>
            <h2 id="showcase-title" className="text-balance text-3xl font-semibold tracking-[-0.04em] text-landing-ink sm:text-4xl lg:text-[2.75rem]">One Platform. Real Road Inspections.</h2>
          </div>
          <div className="flex flex-col gap-4 lg:items-end">
            <p className="max-w-2xl text-base leading-7 text-landing-muted lg:text-right">What the platform does today, with the model it actually serves. Every figure in the dashboard comes from your own saved inspections.</p>
            <Link href="/dashboard" className="group inline-flex items-center gap-2 text-sm font-semibold text-landing-deep-emerald transition-colors hover:text-landing-emerald focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-landing-emerald focus-visible:ring-offset-2">
              Open the dashboard <ArrowUpRight className="size-4 transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5" aria-hidden />
            </Link>
          </div>
        </div>

        <div className="overflow-hidden rounded-[1.6rem] border border-landing-forest/15 bg-landing-forest p-2 shadow-[0_30px_80px_-42px_rgba(16,30,45,.55)] sm:rounded-[2rem] sm:p-3">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-t-[1.2rem] border-b border-white/10 bg-landing-forest px-4 py-3.5 text-white sm:px-5">
            <div className="flex items-center gap-3">
              <div className="flex gap-1.5" aria-hidden><span className="size-2 rounded-full bg-white/25" /><span className="size-2 rounded-full bg-white/25" /><span className="size-2 rounded-full bg-white/25" /></div>
              <span className="hidden h-4 border-l border-white/15 sm:block" aria-hidden />
              <span className="text-xs font-semibold tracking-wide">SmartMunicipality <span className="font-normal text-white/50">/ Platform capabilities</span></span>
            </div>
          </div>

          <div className="grid overflow-hidden rounded-b-[1.2rem] bg-background lg:grid-cols-[176px_minmax(0,1fr)]">
            <aside className="hidden border-r border-landing-forest/8 bg-white p-4 lg:block" aria-label="Dashboard links">
              <div className="mb-5 flex items-center gap-2 rounded-xl bg-landing-light-mint px-3 py-2 text-[11px] font-semibold text-landing-deep-emerald">
                <span className="flex size-6 items-center justify-center rounded-lg bg-landing-deep-emerald text-white"><MapPinned className="size-3.5" aria-hidden /></span>
                City operations
              </div>
              <nav aria-label="Dashboard links" className="flex flex-col gap-1">
                <Link href="/dashboard/road-damage" className="flex items-center gap-2 rounded-lg px-2.5 py-2 text-[11px] text-landing-muted transition-colors hover:bg-landing-light-mint hover:text-landing-forest"><ScanSearch className="size-3.5" aria-hidden /> Road damage</Link>
                <Link href="/dashboard/anomalies" className="flex items-center gap-2 rounded-lg px-2.5 py-2 text-[11px] text-landing-muted transition-colors hover:bg-landing-light-mint hover:text-landing-forest"><ListChecks className="size-3.5" aria-hidden /> Review</Link>
                <Link href="/dashboard/map" className="flex items-center gap-2 rounded-lg px-2.5 py-2 text-[11px] text-landing-muted transition-colors hover:bg-landing-light-mint hover:text-landing-forest"><MapPinned className="size-3.5" aria-hidden /> Map</Link>
                <Link href="/dashboard/analytics" className="flex items-center gap-2 rounded-lg px-2.5 py-2 text-[11px] text-landing-muted transition-colors hover:bg-landing-light-mint hover:text-landing-forest"><BarChart3 className="size-3.5" aria-hidden /> Analytics</Link>
                <Link href="/dashboard/waste" className="flex items-center gap-2 rounded-lg px-2.5 py-2 text-[11px] text-landing-muted transition-colors hover:bg-landing-light-mint hover:text-landing-forest"><Trash2 className="size-3.5" aria-hidden /> Waste (n/a)</Link>
              </nav>
            </aside>

            <div className="min-w-0 p-3 sm:p-5 lg:p-6">
              <dl className="mb-4 grid grid-cols-2 gap-2 sm:grid-cols-4 sm:gap-3" aria-label="Served model">
                {MODEL_FACTS.map(({ label, value, icon: Icon }) => (
                  <div key={label} className="min-w-0 rounded-xl border border-landing-forest/8 bg-white p-3 shadow-[0_8px_22px_-20px_rgba(16,30,45,.4)] sm:p-3.5">
                    <div className="mb-2 flex items-center justify-between gap-2"><dt className="truncate text-[9px] font-medium text-landing-muted sm:text-[10px]">{label}</dt><Icon className="size-3.5 shrink-0 text-landing-emerald" aria-hidden /></div>
                    <dd className="font-mono text-sm font-semibold tracking-tight text-landing-ink sm:text-base">{value}</dd>
                  </div>
                ))}
              </dl>
              <ul className="divide-y divide-landing-forest/8 overflow-hidden rounded-xl border border-landing-forest/8 bg-white" aria-label="Features">
                {FEATURES.map((f) => (
                  <li key={f.title} className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-3 px-3.5 py-3">
                    <div className="min-w-0">
                      <Link href={f.href} className="text-[12px] font-semibold text-landing-ink hover:text-landing-emerald">{f.title}</Link>
                      <p className="mt-0.5 text-[11px] leading-5 text-landing-muted">{f.body}</p>
                    </div>
                    <span className={`rounded-full px-2 py-1 text-[9px] font-semibold ${f.status === 'Available' ? 'bg-landing-light-mint text-landing-deep-emerald' : 'bg-muted text-muted-foreground'}`}>{f.status}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>
        <p className="text-center text-[11px] leading-5 text-landing-muted">Validation mIoU measured on the Pothole Mix v2 validation split (foreground classes). Regions are model output, not confirmed defects.</p>
      </div>
    </section>
  )
}
