import { FallbackImage } from '@/components/shared/fallback-image'
import Link from 'next/link'
import { ArrowRight, BarChart3, MapPinned, Recycle, ScanLine } from 'lucide-react'
import { DroneLayer } from './drone-fleet/drone-layer'

const SOLUTIONS = [
  {
    title: 'AI Road Damage Detection',
    eyebrow: 'Infrastructure',
    body: 'Segment cracks and potholes in road imagery, then review regions and assign a manual severity.',
    href: '/dashboard/road-damage',
    icon: ScanLine,
    image: '/images/road-inspection.png',
    imageAlt: 'A city boulevard with a pothole in the foreground and an inspection vehicle in the distance',
  },
  {
    title: 'Smart Waste Management',
    eyebrow: 'Environmental services',
    body: 'Planned module: no waste model is served yet, so no waste analysis is available today.',
    href: '/dashboard/waste',
    icon: Recycle,
    image: '/images/feature-waste-management.png',
    imageAlt: 'Green, blue, and orange recycling bins in a clean modern city plaza',
  },
  {
    title: 'Interactive City Map',
    eyebrow: 'Geospatial operations',
    body: 'See inspections whose photos carry real GPS data, coloured by review status.',
    href: '/dashboard/map',
    icon: MapPinned,
    image: '/images/feature-city-map.png',
    imageAlt: 'Aerial city map with colored markers highlighting service issues',
  },
  {
    title: 'Operational Analytics',
    eyebrow: 'Decision support',
    body: 'Follow inspection volumes, crack/pothole trends and review status over time.',
    href: '/dashboard/analytics',
    icon: BarChart3,
    image: '/images/feature-operational-analytics.png',
    imageAlt: 'Operational analytics dashboard with KPI cards, bar charts, and a trend line',
  },
]

export function Solutions() {
  return (
    <section id="solutions" aria-labelledby="solutions-title" className="relative isolate scroll-mt-20 bg-white">
      <DroneLayer section="solutions" />
      <div className="mx-auto flex max-w-[1440px] flex-col gap-12 px-5 py-20 sm:px-8 sm:py-24 lg:px-12 xl:px-16">
        <div className="flex max-w-2xl flex-col gap-4">
          <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.18em] text-landing-emerald">Solutions</p>
          <h2 id="solutions-title" className="text-balance text-3xl font-semibold tracking-[-0.04em] text-landing-ink sm:text-4xl lg:text-[2.75rem]">Powerful AI Solutions for Smarter Cities</h2>
          <p className="max-w-xl text-base leading-7 text-landing-muted">Everything municipalities need to monitor, analyze and improve urban environments.</p>
        </div>
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {SOLUTIONS.map(({ title, eyebrow, body, href, icon: Icon, image, imageAlt }) => (
            <Link
              key={title}
              href={href}
              className="group flex min-h-[360px] flex-col rounded-2xl border border-landing-forest/10 bg-white p-4 shadow-[0_12px_35px_-28px_rgba(16,30,45,.28)] transition-all duration-300 hover:-translate-y-1 hover:border-landing-emerald/25 hover:shadow-[0_22px_42px_-28px_rgba(16,30,45,.3)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-landing-emerald focus-visible:ring-offset-2 sm:p-5"
            >
              <div className="relative mb-5 flex aspect-[16/9] items-center justify-between overflow-hidden rounded-xl bg-landing-light-mint p-4">
                {image ? (
                  <FallbackImage src={image} alt={imageAlt} fill sizes="(min-width: 1280px) 25vw, (min-width: 640px) 50vw, 100vw" className="object-cover transition-transform duration-700 group-hover:scale-[1.04]" />
                ) : (
                  <div className="absolute inset-0 bg-gradient-to-br from-landing-light-mint via-white to-landing-soft-mint/75" aria-hidden />
                )}
                <div className="absolute inset-0 bg-gradient-to-t from-landing-forest/35 via-transparent to-transparent" aria-hidden />
                <span className="relative z-10 flex size-10 items-center justify-center rounded-xl border border-white/35 bg-landing-forest/75 text-landing-bright shadow-lg backdrop-blur-md">
                  <Icon className="size-5" aria-hidden />
                </span>
                <span className="relative z-10 ml-auto flex size-9 items-center justify-center rounded-full border border-white/25 bg-landing-forest/65 text-white shadow-lg backdrop-blur-md transition-all duration-300 group-hover:bg-landing-emerald">
                  <ArrowRight className="size-4 transition-transform group-hover:translate-x-0.5" aria-hidden />
                </span>
                {!image && <span className="absolute bottom-4 left-4 font-mono text-[9px] uppercase tracking-[0.16em] text-landing-ink/55">{title === 'Interactive City Map' ? 'Spatial view' : 'Trend signals'}</span>}
              </div>
              <div className="flex flex-1 flex-col px-1 pb-2">
                <p className="mb-2 font-mono text-[9px] font-semibold uppercase tracking-[0.16em] text-landing-emerald">{eyebrow}</p>
                <h3 className="mb-3 text-lg font-semibold leading-snug tracking-tight text-landing-ink">{title}</h3>
                <p className="text-sm leading-6 text-landing-muted">{body}</p>
              </div>
            </Link>
          ))}
        </div>
      </div>
    </section>
  )
}
