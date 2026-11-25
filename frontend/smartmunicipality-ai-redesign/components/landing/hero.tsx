import { FallbackImage } from '@/components/shared/fallback-image'
import Link from 'next/link'
import { Activity, ArrowDown, ArrowRight, MapPinned, ScanSearch, Sparkles } from 'lucide-react'
import styles from './hero.module.css'
import { DroneLayer } from './drone-fleet/drone-layer'

export function Hero() {
  return (
    <section id="top" aria-labelledby="hero-title" className={`${styles.hero} relative isolate scroll-mt-20 overflow-hidden text-white`}>
      <FallbackImage
        src="/images/hero-drone-city.png"
        alt="Aerial view of a modern coastal city at dusk with turquoise-lit streets and coral-lit civic architecture"
        fill
        priority
        quality={75}
        sizes="100vw"
        className={`object-cover ${styles.backgroundImage}`}
      />
      <div className={`absolute inset-0 ${styles.overlay}`} aria-hidden="true" />
      <div className={`absolute inset-0 ${styles.ambient}`} aria-hidden="true" />
      <div className={`absolute inset-0 ${styles.cityGrid}`} aria-hidden="true" />
      <svg className={styles.flowSvg} viewBox="0 0 1600 900" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
        <defs>
          <linearGradient id="hero-flow-gradient" x1="0" y1="1" x2="1" y2="0">
            <stop offset="0" stopColor="var(--landing-emerald)" stopOpacity="0.08" />
            <stop offset="0.52" stopColor="var(--landing-bright)" stopOpacity="0.82" />
            <stop offset="1" stopColor="var(--landing-light-mint)" stopOpacity="0.32" />
          </linearGradient>
        </defs>
        <path className={styles.routeBase} d="M610 720 C780 640 760 430 990 410 S1245 285 1590 210" />
        <path className={`${styles.routeLine} ${styles.routeOne}`} d="M610 720 C780 640 760 430 990 410 S1245 285 1590 210" />
        <path className={styles.routeBase} d="M770 115 C925 215 950 385 1165 500 S1395 665 1600 630" />
        <path className={`${styles.routeLine} ${styles.routeTwo}`} d="M770 115 C925 215 950 385 1165 500 S1395 665 1600 630" />
        <circle className={styles.locationPoint} cx="990" cy="410" r="5" />
        <circle className={`${styles.locationPoint} ${styles.locationPointDelayed}`} cx="1245" cy="285" r="4" />
        <circle className={`${styles.locationPoint} ${styles.locationPointDelayed}`} cx="1165" cy="500" r="4" />
      </svg>

      <div className={styles.droneScene} aria-hidden="true">
        <div className={styles.droneFlight}>
          <span className={styles.scanCone} />
          <div className={styles.scanRadar}>
            <span className={styles.radarSweep} />
            <span className={styles.detectionPoint} />
            <span className={styles.detectionLabel}>Pothole detected</span>
          </div>
          <span className={styles.droneHud}>
            <span className={styles.droneStatusDot} />
            AI Detection
          </span>
          <span className={`${styles.droneHud} ${styles.liveLabel}`}>
            <span className={styles.droneStatusDot} />
            Live Monitoring
          </span>
          <span className={styles.scanAreaLabel}>Scanning Area</span>

          <div className={styles.airframe}>
            <span className={`${styles.arm} ${styles.armNorthWest}`} />
            <span className={`${styles.arm} ${styles.armNorthEast}`} />
            <span className={`${styles.arm} ${styles.armSouthWest}`} />
            <span className={`${styles.arm} ${styles.armSouthEast}`} />
            <span className={`${styles.rotor} ${styles.rotorNorthWest}`}><span className={styles.propeller} /></span>
            <span className={`${styles.rotor} ${styles.rotorNorthEast}`}><span className={styles.propeller} /></span>
            <span className={`${styles.rotor} ${styles.rotorSouthWest}`}><span className={styles.propeller} /></span>
            <span className={`${styles.rotor} ${styles.rotorSouthEast}`}><span className={styles.propeller} /></span>
            <span className={styles.fuselage} />
            <span className={styles.cameraGimbal}><span className={styles.cameraLens} /></span>
            <span className={styles.droneLed} />
          </div>
        </div>
      </div>

      <DroneLayer section="hero" elevated />

      <div className="relative z-10 mx-auto grid min-h-[calc(100svh-4.5rem)] max-w-[1440px] items-center gap-10 px-5 py-14 sm:px-8 sm:py-16 lg:grid-cols-[minmax(0,1.08fr)_minmax(0,.92fr)] lg:gap-8 lg:px-12 lg:py-10 xl:px-16">
        <div className={`flex max-w-[700px] flex-col items-start gap-6 ${styles.heroContent}`}>
          <span className="inline-flex items-center gap-2.5 rounded-full border border-[#F7F8F6]/25 bg-[#263B40]/50 px-4 py-2.5 font-mono text-[10px] font-semibold uppercase tracking-[0.19em] text-[#F7F8F6] shadow-lg shadow-black/10 backdrop-blur-xl sm:text-[11px]">
            <Sparkles className="size-3.5 text-[#FF9078]" aria-hidden="true" />
            Intelligent City Management
          </span>

          <h1 id="hero-title" className="max-w-[700px] text-balance text-[2.85rem] font-semibold leading-[1.02] tracking-[-0.055em] sm:text-6xl lg:text-[3.9rem] xl:text-[4.35rem]">
            Building Smarter Cities <span className="display-highlight text-[#FF9078]">with Artificial Intelligence.</span>
          </h1>

          <p className="max-w-[590px] text-pretty text-base leading-7 text-[#F7F8F6]/85 sm:text-lg sm:leading-8">
            Transform urban challenges into intelligent decisions. Detect, analyze and manage city infrastructure with AI-powered solutions.
          </p>

          <div className="flex flex-wrap items-center gap-3 pt-1">
            <Link href="/dashboard" className="group inline-flex h-12 items-center justify-center gap-2.5 rounded-full bg-[#168C91] px-6 text-sm font-semibold text-white shadow-[0_12px_32px_-12px_rgba(22,140,145,.45)] transition-all duration-300 hover:-translate-y-0.5 hover:bg-[#FF9078] hover:text-[#263B40] hover:shadow-[0_16px_38px_-12px_rgba(85,185,176,.42)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#FF9078] focus-visible:ring-offset-2 focus-visible:ring-offset-[#263B40]">
              Explore Platform <ArrowRight className="size-4 transition-transform duration-300 group-hover:translate-x-1" aria-hidden="true" />
            </Link>
            <a href="#solutions" className="group inline-flex h-12 items-center justify-center gap-2.5 rounded-full border border-[#F7F8F6]/35 bg-white/[0.04] px-6 text-sm font-semibold text-white backdrop-blur-sm transition-all duration-300 hover:border-[#FF9078]/75 hover:bg-white/[0.1] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#FF9078] focus-visible:ring-offset-2 focus-visible:ring-offset-[#263B40]">
              Discover Solutions <ArrowDown className="size-4 transition-transform duration-300 group-hover:translate-y-1" aria-hidden="true" />
            </a>
          </div>

          <div className="mt-2 flex flex-wrap items-center gap-x-5 gap-y-2 border-t border-[#F7F8F6]/20 pt-5 text-[11px] font-medium tracking-wide text-[#F7F8F6]/75 sm:text-xs">
            <span className="inline-flex items-center gap-2"><MapPinned className="size-4 text-[#FF9078]" aria-hidden="true" /> Connected city infrastructure</span>
            <span className="inline-flex items-center gap-2"><Activity className="size-4 text-[#FF9078]" aria-hidden="true" /> Sample data shown in platform views</span>
          </div>
        </div>

        <div className="relative hidden min-h-[480px] lg:block" role="group" aria-label="Smart city intelligence preview">
          <div className={`${styles.glassCard} ${styles.floatMonitor} absolute right-[4%] top-[18%] w-[270px] rounded-2xl p-4`}>
            <div className="mb-3 flex items-center justify-between">
              <span className="inline-flex size-9 items-center justify-center rounded-xl bg-[#FF9078]/15 text-[#FF9078]"><Activity className="size-4" aria-hidden="true" /></span>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-[#FF9078]/30 bg-[#FF9078]/12 px-2.5 py-1 font-mono text-[9px] uppercase tracking-[0.14em] text-[#F7F8F6]"><span className={styles.statusDot} /> City signal</span>
            </div>
            <p className="font-mono text-[9px] uppercase tracking-[0.17em] text-[#F7F8F6]/75">Urban intelligence</p>
            <p className="mt-1 text-sm font-semibold text-white">AI-powered city monitoring</p>
            <p className="mt-1.5 text-xs leading-5 text-[#F7F8F6]/75">Connected infrastructure, brought into focus.</p>
          </div>

          <div className={`${styles.glassCard} ${styles.floatRoad} absolute bottom-[21%] left-[6%] w-[292px] rounded-2xl p-4`}>
            <div className="flex items-center gap-3">
              <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-[#168C91]/25 text-[#FF9078]"><ScanSearch className="size-5" aria-hidden="true" /></span>
              <span className="min-w-0"><span className="block font-mono text-[9px] uppercase tracking-[0.15em] text-[#F7F8F6]/75">Road infrastructure detection</span><span className="mt-1 block truncate text-sm font-semibold text-white">Image-based surface review</span></span>
            </div>
          </div>

          <div className={`${styles.glassCard} ${styles.floatInsight} absolute bottom-[10%] right-[1%] inline-flex items-center gap-2.5 rounded-full px-4 py-2.5`}>
            <MapPinned className="size-4 text-[#FF9078]" aria-hidden="true" />
            <span className="text-xs font-medium text-white">Real-time city insights</span>
          </div>
        </div>

        <div className="flex flex-wrap gap-2 lg:hidden" role="group" aria-label="Platform capabilities">
          <span className="rounded-full border border-[#F7F8F6]/25 bg-[#263B40]/55 px-3 py-2 text-[11px] text-[#F7F8F6]/90 backdrop-blur-lg">AI city monitoring</span>
          <span className="rounded-full border border-[#F7F8F6]/25 bg-[#263B40]/55 px-3 py-2 text-[11px] text-[#F7F8F6]/90 backdrop-blur-lg">Road infrastructure detection</span>
          <span className="rounded-full border border-[#F7F8F6]/25 bg-[#263B40]/55 px-3 py-2 text-[11px] text-[#F7F8F6]/90 backdrop-blur-lg">Urban intelligence</span>
        </div>
      </div>
    </section>
  )
}

