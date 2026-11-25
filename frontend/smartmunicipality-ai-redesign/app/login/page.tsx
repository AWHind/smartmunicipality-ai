import type { Metadata } from 'next'
import Link from 'next/link'
import { Building2 } from 'lucide-react'
import { AuthCard } from '@/components/auth/auth-card'
import { LoginForm } from '@/components/auth/login-form'
import { getSafeAuthRedirectPath } from '@/lib/supabase/auth-redirect'

export const metadata: Metadata = { title: 'Sign in' }

type LoginPageProps = {
  searchParams: Promise<{
    next?: string
    error?: string
  }>
}

/* ================================================================== */
/* Visual layer — purely decorative (aria-hidden), CSS/SVG only.       */
/* Nothing below touches auth, validation, routing or data.            */
/* Colours come from the project's own tokens (--primary, --border…).  */
/* ================================================================== */

// Project emerald (falls back to emerald-600) and a restrained cyan accent.
const EM_FILL = { fill: 'var(--sm-em)' } as const
const EM_STROKE = { stroke: 'var(--sm-em)' } as const
const EM_STOP = { stopColor: 'var(--sm-em)' } as const

/** Deterministic PRNG so the skyline is identical on every render (no hydration drift). */
function rng(seed: number) {
  let s = seed
  return () => {
    s |= 0
    s = (s + 0x6d2b79f5) | 0
    let t = Math.imul(s ^ (s >>> 15), 1 | s)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

type Building = { x: number; w: number; h: number; antenna: boolean; win: 'a' | 'b' | 'c' }

function skyline(seed: number, minH: number, maxH: number, minW: number, maxW: number): Building[] {
  const r = rng(seed)
  const out: Building[] = []
  let x = -30
  while (x < 1630) {
    const w = minW + r() * (maxW - minW)
    const h = minH + r() * (maxH - minH)
    const pick = r()
    out.push({ x, w, h, antenna: r() > 0.84, win: pick < 0.4 ? 'a' : pick < 0.75 ? 'b' : 'c' })
    x += w + r() * 5
  }
  return out
}

const BASE = 600
const FAR = skyline(11, 90, 300, 40, 90)
const MID = skyline(23, 70, 240, 46, 100)
const NEAR = skyline(37, 40, 170, 56, 120)

// A handful of "live" windows that softly blink on the nearest layer.
const BLINKS = (() => {
  const r = rng(91)
  return Array.from({ length: 16 }, (_, i) => {
    const b = NEAR[Math.floor(r() * NEAR.length)]
    return {
      x: Math.round(b.x + 8 + r() * Math.max(8, b.w - 22)),
      y: Math.round(BASE - b.h + 12 + r() * Math.max(10, b.h - 34)),
      delay: (i * 0.9 + r() * 2).toFixed(2),
      dur: (4 + r() * 5).toFixed(2),
      emerald: r() > 0.5,
    }
  })
})()

const CSS = `
.sm-login {
  color-scheme: light;
  --sm-em: var(--primary, #059669);
  --sm-cy: #06b6d4;
}

/* ---- ONE page: the login is its own full-screen surface. Anything the auth layout draws
        around it (side panel, duplicate header/footer, decorative blobs) is hidden so only
        this page shows. Notification regions are left alone. ---- */
body:has(.sm-login) { overflow: hidden; }
body :has(.sm-login):not(.sm-login)::before,
body :has(.sm-login):not(.sm-login)::after { display: none !important; }
body :has(.sm-login):not(.sm-login) > :not(.sm-login):not(:has(.sm-login)):not(script):not(style):not([aria-live]):not([role]):not([data-sonner-toaster]):not(section):not(ol) {
  visibility: hidden !important;
}

/* ---- Keep ONLY the card. <AuthCard> draws its own shell (brand header, footer, gradient
        panel, min-height); this page already provides header/footer/background, so the
        shell is flattened from the outside and only the white card + form remain. ---- */
.sm-auth > :has(a[href="/"]) { display: contents !important; }
.sm-auth :is(header, footer):not(:has(form)) { display: none !important; }
.sm-auth :has(a[href="/"]):not(:has(form)):not(.sm-auth) { display: none !important; }
.sm-auth > :has(a[href="/"]) > :last-child:not(:has(form)) { display: none !important; }
.sm-auth div[aria-hidden="true"]:not(:has(form)) { display: none !important; }
.sm-auth > *::before, .sm-auth > *::after { background: none !important; }

/* ---- drone flight path (slow drift + sway) ---- */
.sm-fly   { animation: sm-fly 18s ease-in-out infinite alternate; will-change: transform; }
.sm-bob   { animation: sm-bob 3.8s ease-in-out infinite; will-change: transform; }
.sm-tilt  { transform-origin: 50% 40%; animation: sm-tilt 7s ease-in-out infinite alternate; }
@keyframes sm-fly {
  0%   { transform: translate3d(-4%, 1%, 0)  rotate(-1.4deg); }
  50%  { transform: translate3d(1%, -3%, 0)  rotate(0.8deg); }
  100% { transform: translate3d(5%, 0%, 0)   rotate(1.8deg); }
}
@keyframes sm-bob  { 0%,100% { transform: translateY(0); } 50% { transform: translateY(-12px); } }
@keyframes sm-tilt { 0% { transform: rotate(-1.2deg); } 100% { transform: rotate(1.2deg); } }

/* ---- rotors ---- */
.sm-spin { transform-box: fill-box; transform-origin: center; animation: sm-spin .42s linear infinite; }
@keyframes sm-spin { to { transform: rotate(360deg); } }

/* ---- AI scanning beam ---- */
.sm-beam { animation: sm-beam 4.2s ease-in-out infinite; }
@keyframes sm-beam { 0%,100% { opacity: .72; } 50% { opacity: 1; } }
.sm-scan { opacity: 0; animation: sm-scan 3.8s linear infinite; }
@keyframes sm-scan {
  0%   { transform: translateY(0);     opacity: 0; }
  15%  { opacity: 1; }
  85%  { opacity: 1; }
  100% { transform: translateY(190px); opacity: 0; }
}
.sm-ring { transform-box: fill-box; transform-origin: center; opacity: .35; animation: sm-ring 3.8s ease-out infinite; }
@keyframes sm-ring { 0% { transform: scale(.55); opacity: .7; } 100% { transform: scale(1.18); opacity: 0; } }

/* ---- lights ---- */
.sm-led { animation: sm-led 2.4s ease-in-out infinite; }
@keyframes sm-led { 0%,100% { opacity: .45; } 50% { opacity: 1; } }
.sm-blink { opacity: .08; animation: sm-blink ease-in-out infinite; }
@keyframes sm-blink { 0%,100% { opacity: .06; } 50% { opacity: .85; } }
.sm-beacon { animation: sm-led 3.2s ease-in-out infinite; }

/* ---- atmosphere ---- */
.sm-haze  { animation: sm-haze 26s ease-in-out infinite alternate; }
@keyframes sm-haze { 0% { transform: translateX(-3%); } 100% { transform: translateX(3%); } }
.sm-car   { animation: sm-car linear infinite; }
@keyframes sm-car { from { transform: translateX(-120px); } to { transform: translateX(1720px); } }

/* ---- floating detection tags ---- */
.sm-chip  { animation: sm-chip 6s ease-in-out infinite; }
@keyframes sm-chip { 0%,100% { transform: translateY(0); } 50% { transform: translateY(-6px); } }

/* ---- form entrance ---- */
.sm-rise { animation: sm-rise .7s cubic-bezier(.2,.7,.2,1) both; }
@keyframes sm-rise { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }

/* ---- accessibility: respect reduced motion (scene becomes a still image) ---- */
@media (prefers-reduced-motion: reduce) {
  .sm-login *, .sm-login *::before, .sm-login *::after {
    animation: none !important;
    transition: none !important;
  }
  .sm-scan { opacity: .45; transform: translateY(70px); }
}
`

function CityScene() {
  return (
    <svg
      className="absolute inset-x-0 bottom-0 h-[58vh] min-h-[320px] w-full"
      viewBox={`0 0 1600 ${BASE}`}
      preserveAspectRatio="xMidYMax slice"
      aria-hidden
      focusable="false"
    >
      <defs>
        <pattern id="sm-win-a" width="12" height="16" patternUnits="userSpaceOnUse">
          <rect x="3" y="4" width="4" height="6" rx=".6" fill="#06b6d4" opacity=".28" />
        </pattern>
        <pattern id="sm-win-b" width="14" height="18" patternUnits="userSpaceOnUse">
          <rect x="4" y="5" width="5" height="7" rx=".6" style={EM_FILL} opacity=".26" />
        </pattern>
        <pattern id="sm-win-c" width="10" height="14" patternUnits="userSpaceOnUse">
          <rect x="3" y="4" width="3" height="5" rx=".5" fill="#64748b" opacity=".2" />
        </pattern>
        <linearGradient id="sm-fade-far" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#eaf1f6" />
          <stop offset="1" stopColor="#f6f9fb" />
        </linearGradient>
        <linearGradient id="sm-fade-mid" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#dde7ef" />
          <stop offset="1" stopColor="#eef3f7" />
        </linearGradient>
        <linearGradient id="sm-fade-near" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#d0dde8" />
          <stop offset="1" stopColor="#e4edf3" />
        </linearGradient>
        <linearGradient id="sm-street" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" style={EM_STOP} stopOpacity="0" />
          <stop offset=".5" stopColor="#06b6d4" stopOpacity=".9" />
          <stop offset="1" style={EM_STOP} stopOpacity="0" />
        </linearGradient>
      </defs>

      {/* far layer */}
      <g opacity=".7">
        {FAR.map((b, i) => (
          <g key={`f${i}`}>
            <rect x={b.x} y={BASE - b.h} width={b.w} height={b.h} fill="url(#sm-fade-far)" />
            <rect x={b.x} y={BASE - b.h} width={b.w} height={b.h} fill={`url(#sm-win-${b.win})`} opacity=".55" />
            <rect x={b.x} y={BASE - b.h} width={b.w} height="1.5" fill="#fff" opacity=".9" />
          </g>
        ))}
      </g>

      {/* mid layer */}
      <g opacity=".92">
        {MID.map((b, i) => (
          <g key={`m${i}`}>
            <rect x={b.x} y={BASE - b.h} width={b.w} height={b.h} fill="url(#sm-fade-mid)" />
            <rect x={b.x} y={BASE - b.h} width={b.w} height={b.h} fill={`url(#sm-win-${b.win})`} opacity=".8" />
            <rect x={b.x} y={BASE - b.h} width={b.w} height="1.5" fill="#fff" opacity=".9" />
            {b.antenna && (
              <>
                <rect x={b.x + b.w / 2 - 1} y={BASE - b.h - 34} width="2" height="34" fill="#b4c6d4" />
                <circle className="sm-beacon" cx={b.x + b.w / 2} cy={BASE - b.h - 36} r="2.4" style={EM_FILL} />
              </>
            )}
          </g>
        ))}
      </g>

      {/* near layer */}
      <g>
        {NEAR.map((b, i) => (
          <g key={`n${i}`}>
            <rect x={b.x} y={BASE - b.h} width={b.w} height={b.h} fill="url(#sm-fade-near)" />
            <rect x={b.x} y={BASE - b.h} width={b.w} height={b.h} fill={`url(#sm-win-${b.win})`} />
            <rect x={b.x} y={BASE - b.h} width={b.w} height="1.5" fill="#fff" opacity=".95" />
            {b.antenna && (
              <>
                <rect x={b.x + b.w / 2 - 1} y={BASE - b.h - 26} width="2" height="26" fill="#a9bfce" />
                <circle className="sm-beacon" cx={b.x + b.w / 2} cy={BASE - b.h - 28} r="2.2" fill="#06b6d4" />
              </>
            )}
          </g>
        ))}
        {BLINKS.map((w, i) => (
          <rect
            key={`w${i}`}
            className="sm-blink"
            x={w.x}
            y={w.y}
            width="5"
            height="7"
            rx=".7"
            fill={w.emerald ? undefined : '#06b6d4'}
            style={{ ...(w.emerald ? EM_FILL : null), animationDelay: `${w.delay}s`, animationDuration: `${w.dur}s` }}
          />
        ))}
      </g>

      {/* street level + slow traffic light-trails */}
      <rect x="0" y={BASE - 5} width="1600" height="5" fill="#cbd5e1" />
      <g>
        <rect className="sm-car" x="0" y={BASE - 3.5} width="90" height="1.6" fill="url(#sm-street)" style={{ animationDuration: '17s' }} />
        <rect className="sm-car" x="0" y={BASE - 2} width="60" height="1.2" fill="url(#sm-street)" style={{ animationDuration: '23s', animationDelay: '-9s' }} />
      </g>
    </svg>
  )
}

/** Perspective-flattened rotor: translucent motion disc + two tapered carbon blades with emerald tips. */
function Rotor({ cx, cy, r }: { cx: number; cy: number; r: number }) {
  const blade = `M9 -3.5 C${r * 0.3} -9 ${r * 0.7} -9.5 ${r} -3 L${r} 3 C${r * 0.7} 5.5 ${r * 0.3} 6 9 3.5 Z`
  const tip = `M${r - 14} -6.2 L${r} -3 L${r} 3 L${r - 14} 5 Z`
  return (
    <g transform={`translate(${cx} ${cy}) scale(1 .24)`}>
      <circle r={r} fill="url(#sm-disc)" />
      <circle r={r} fill="none" stroke="#06b6d4" strokeOpacity=".32" strokeWidth="2" />
      <g className="sm-spin">
        <path d={blade} fill="url(#sm-blade)" />
        <path d={tip} style={EM_FILL} opacity=".9" />
        <g transform="rotate(180)">
          <path d={blade} fill="url(#sm-blade)" />
          <path d={tip} style={EM_FILL} opacity=".9" />
        </g>
      </g>
      <circle r="9" fill="url(#sm-cam)" stroke="#0b0f14" strokeWidth="1.5" />
      <circle r="3.6" style={EM_FILL} className="sm-led" />
    </g>
  )
}

/** Cylindrical motor housing with an emerald accent ring. (cx, cy) = centre of the top face. */
function Motor({ cx, cy, s }: { cx: number; cy: number; s: number }) {
  return (
    <g transform={`translate(${cx} ${cy}) scale(${s})`}>
      <rect x="-15" y="0" width="30" height="13" fill="url(#sm-cyl)" />
      <ellipse cx="0" cy="13" rx="15" ry="6.5" fill="#12161b" />
      <path d="M-15 8 A15 6.5 0 0 0 15 8" fill="none" style={EM_STROKE} strokeWidth="1.8" opacity=".95" />
      <ellipse cx="0" cy="0" rx="15" ry="6.5" fill="#4a5461" stroke="#8b97a6" strokeOpacity=".7" strokeWidth=".7" />
      <ellipse cx="0" cy="0" rx="6" ry="2.6" fill="#161b21" />
    </g>
  )
}

function Drone() {
  const hull = 'M200 140 Q200 104 238 100 L282 100 Q320 104 320 140 Q320 174 286 176 L234 176 Q200 174 200 140 Z'
  return (
    <svg viewBox="0 0 520 440" className="h-auto w-full overflow-visible" aria-hidden focusable="false">
      <defs>
        {/* graphite metals */}
        <linearGradient id="sm-hull" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#6a7482" />
          <stop offset=".3" stopColor="#39414c" />
          <stop offset=".7" stopColor="#20262e" />
          <stop offset="1" stopColor="#0e1216" />
        </linearGradient>
        <linearGradient id="sm-hull-top" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#97a2b0" />
          <stop offset="1" stopColor="#47505c" />
        </linearGradient>
        <linearGradient id="sm-cyl" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stopColor="#161a20" />
          <stop offset=".3" stopColor="#5d6877" />
          <stop offset=".55" stopColor="#38404b" />
          <stop offset="1" stopColor="#101419" />
        </linearGradient>
        <linearGradient id="sm-arm-g" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#778292" />
          <stop offset=".4" stopColor="#3b434e" />
          <stop offset="1" stopColor="#12161b" />
        </linearGradient>
        <linearGradient id="sm-blade" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stopColor="#252b33" />
          <stop offset="1" stopColor="#4d5764" />
        </linearGradient>
        <linearGradient id="sm-visor" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#1a212a" />
          <stop offset="1" stopColor="#04070a" />
        </linearGradient>
        <radialGradient id="sm-cam" cx=".35" cy=".3" r=".9">
          <stop offset="0" stopColor="#707b8a" />
          <stop offset="1" stopColor="#161b21" />
        </radialGradient>
        <radialGradient id="sm-lens" cx=".5" cy=".5" r=".5">
          <stop offset="0" stopColor="#a5f3fc" />
          <stop offset=".3" stopColor="#0e7490" />
          <stop offset=".7" stopColor="#062a35" />
          <stop offset="1" stopColor="#02090c" />
        </radialGradient>
        <radialGradient id="sm-disc" cx=".5" cy=".5" r=".5">
          <stop offset="0" stopColor="#334155" stopOpacity="0" />
          <stop offset=".75" stopColor="#334155" stopOpacity=".06" />
          <stop offset="1" stopColor="#334155" stopOpacity=".18" />
        </radialGradient>
        <pattern id="sm-carbon" width="4" height="4" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <rect width="2" height="4" fill="#000" opacity=".22" />
        </pattern>

        {/* light + beam */}
        <radialGradient id="sm-aura" cx=".5" cy=".5" r=".5">
          <stop offset="0" stopColor="#06b6d4" stopOpacity=".2" />
          <stop offset=".6" style={EM_STOP} stopOpacity=".08" />
          <stop offset="1" stopColor="#06b6d4" stopOpacity="0" />
        </radialGradient>
        <linearGradient id="sm-beam-fill" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#06b6d4" stopOpacity=".4" />
          <stop offset=".6" style={EM_STOP} stopOpacity=".15" />
          <stop offset="1" style={EM_STOP} stopOpacity=".04" />
        </linearGradient>
        <linearGradient id="sm-scan-band" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#06b6d4" stopOpacity="0" />
          <stop offset=".5" stopColor="#06b6d4" stopOpacity=".7" />
          <stop offset="1" stopColor="#06b6d4" stopOpacity="0" />
        </linearGradient>
        <clipPath id="sm-beam-clip">
          <polygon points="260,200 128,412 392,412" />
        </clipPath>
        <clipPath id="sm-hull-clip">
          <path d={hull} />
        </clipPath>
        <filter id="sm-glow" x="-100%" y="-100%" width="300%" height="300%">
          <feGaussianBlur stdDeviation="3.5" />
        </filter>
        <filter id="sm-sheen" x="-20%" y="-20%" width="140%" height="140%">
          <feGaussianBlur stdDeviation="2" />
        </filter>
      </defs>

      {/* glow aura */}
      <ellipse cx="260" cy="150" rx="250" ry="150" fill="url(#sm-aura)" />

      {/* scanning beam + footprint */}
      <g className="sm-beam">
        <polygon points="260,200 128,412 392,412" fill="url(#sm-beam-fill)" />
        <g clipPath="url(#sm-beam-clip)">
          <rect className="sm-scan" x="120" y="205" width="280" height="16" fill="url(#sm-scan-band)" />
        </g>
        <line x1="260" y1="200" x2="128" y2="412" stroke="#0891b2" strokeOpacity=".3" strokeWidth="1" />
        <line x1="260" y1="200" x2="392" y2="412" stroke="#0891b2" strokeOpacity=".3" strokeWidth="1" />
        <ellipse cx="260" cy="412" rx="132" ry="18" style={EM_FILL} opacity=".07" />
        <ellipse cx="260" cy="412" rx="132" ry="18" fill="none" style={EM_STROKE} strokeOpacity=".6" strokeWidth="1.2" strokeDasharray="5 6" />
        <ellipse className="sm-ring" cx="260" cy="412" rx="132" ry="18" fill="none" style={EM_STROKE} strokeWidth="1.5" />
        <ellipse className="sm-ring" cx="260" cy="412" rx="132" ry="18" fill="none" stroke="#06b6d4" strokeWidth="1" style={{ animationDelay: '-1.9s' }} />
        <g style={EM_STROKE} strokeOpacity=".9" strokeWidth="1.6" fill="none" strokeLinecap="round">
          <path d="M214 400 v-8 h10" />
          <path d="M306 400 v-8 h-10" />
          <path d="M214 416 v8 h10" />
          <path d="M306 416 v8 h-10" />
        </g>
      </g>

      {/* ---------------- drone (bobs + tilts as one body) ---------------- */}
      <g className="sm-bob" style={{ filter: 'drop-shadow(0 18px 18px rgb(15 23 42 / 0.26))' }}>
        <g className="sm-tilt">
          {/* back rotors (farther → smaller) */}
          <Rotor cx={122} cy={84} r={54} />
          <Rotor cx={398} cy={84} r={54} />

          {/* back arms (tapered, shaded like cylinders) */}
          <path d="M240 118 L238 136 L130 102 L128 86 Z" fill="url(#sm-arm-g)" stroke="#0b0f14" strokeOpacity=".6" strokeWidth=".8" />
          <path d="M280 118 L282 136 L390 102 L392 86 Z" fill="url(#sm-arm-g)" stroke="#0b0f14" strokeOpacity=".6" strokeWidth=".8" />
          <line x1="239" y1="119" x2="129" y2="87" stroke="#a9b4c2" strokeOpacity=".55" strokeWidth="1.2" />
          <line x1="281" y1="119" x2="391" y2="87" stroke="#a9b4c2" strokeOpacity=".55" strokeWidth="1.2" />
          <Motor cx={122} cy={90} s={0.85} />
          <Motor cx={398} cy={90} s={0.85} />

          {/* landing skids: carbon legs + rubber feet */}
          <g fill="none" strokeLinecap="round" strokeLinejoin="round">
            <path d="M220 166 L198 206 Q196 212 190 212 L168 212" stroke="#2a313a" strokeWidth="4.5" />
            <path d="M220 166 L198 206 Q196 212 190 212 L168 212" stroke="#7d8896" strokeOpacity=".6" strokeWidth="1.2" transform="translate(-1 -1)" />
            <path d="M300 166 L322 206 Q324 212 330 212 L352 212" stroke="#2a313a" strokeWidth="4.5" />
            <path d="M300 166 L322 206 Q324 212 330 212 L352 212" stroke="#7d8896" strokeOpacity=".6" strokeWidth="1.2" transform="translate(-1 -1)" />
          </g>
          <ellipse cx="166" cy="212.5" rx="9" ry="2.6" fill="#0e1216" />
          <ellipse cx="354" cy="212.5" rx="9" ry="2.6" fill="#0e1216" />

          {/* front arms (closer → thicker) */}
          <path d="M234 134 L232 160 L106 190 L100 166 Z" fill="url(#sm-arm-g)" stroke="#0b0f14" strokeOpacity=".6" strokeWidth=".8" />
          <path d="M286 134 L288 160 L414 190 L420 166 Z" fill="url(#sm-arm-g)" stroke="#0b0f14" strokeOpacity=".6" strokeWidth=".8" />
          <line x1="233" y1="136" x2="101" y2="167" stroke="#a9b4c2" strokeOpacity=".6" strokeWidth="1.4" />
          <line x1="287" y1="136" x2="419" y2="167" stroke="#a9b4c2" strokeOpacity=".6" strokeWidth="1.4" />
          <Motor cx={92} cy={172} s={1.15} />
          <Motor cx={428} cy={172} s={1.15} />

          {/* antennas */}
          <g strokeLinecap="round">
            <line x1="236" y1="103" x2="228" y2="74" stroke="#2a313a" strokeWidth="2.4" />
            <line x1="284" y1="103" x2="292" y2="74" stroke="#2a313a" strokeWidth="2.4" />
          </g>
          <circle className="sm-led" cx="228" cy="73" r="2.2" style={EM_FILL} />
          <circle className="sm-led" cx="292" cy="73" r="2.2" fill="#06b6d4" style={{ animationDelay: '-1.2s' }} />

          {/* ---- hull ---- */}
          <path d={hull} fill="url(#sm-hull)" />
          <g clipPath="url(#sm-hull-clip)">
            <ellipse cx="260" cy="106" rx="72" ry="26" fill="url(#sm-hull-top)" opacity=".85" />
            <ellipse cx="260" cy="106" rx="72" ry="26" fill="url(#sm-carbon)" />
            <path d="M205 130 Q213 108 240 102 L264 101 Q234 108 224 134 Z" fill="#fff" opacity=".26" filter="url(#sm-sheen)" />
            <ellipse cx="260" cy="184" rx="86" ry="22" fill="#000" opacity=".4" />
            {/* panel seams, vents, rivets */}
            <path d="M227 104 Q221 140 231 176" fill="none" stroke="#0b0f14" strokeOpacity=".6" strokeWidth="1" />
            <path d="M293 104 Q299 140 289 176" fill="none" stroke="#0b0f14" strokeOpacity=".6" strokeWidth="1" />
            <g fill="#06090c" opacity=".75">
              <rect x="205" y="132" width="13" height="2" rx="1" />
              <rect x="205" y="138" width="13" height="2" rx="1" />
              <rect x="205" y="144" width="13" height="2" rx="1" />
              <rect x="302" y="132" width="13" height="2" rx="1" />
              <rect x="302" y="138" width="13" height="2" rx="1" />
              <rect x="302" y="144" width="13" height="2" rx="1" />
            </g>
            <g fill="#9aa5b3" opacity=".8">
              <circle cx="226" cy="112" r=".9" />
              <circle cx="294" cy="112" r=".9" />
              <circle cx="232" cy="164" r=".9" />
              <circle cx="288" cy="164" r=".9" />
            </g>
          </g>
          <path d={hull} fill="none" stroke="#06090c" strokeOpacity=".7" strokeWidth="1" />
          <path d="M203 134 Q203 108 238 102" fill="none" stroke="#fff" strokeOpacity=".4" strokeWidth="1" />
          {/* emerald rim light (lower right) */}
          <path d="M319 140 Q320 171 288 176" fill="none" style={EM_STROKE} strokeOpacity=".6" strokeWidth="1.3" />

          {/* nose: vision-sensor visor */}
          <rect x="222" y="121" width="76" height="32" rx="13" fill="url(#sm-visor)" stroke="#000" strokeOpacity=".7" />
          <rect x="223.5" y="122.5" width="73" height="29" rx="12" fill="none" stroke="#3a4552" strokeOpacity=".8" />
          <polygon points="227,124 262,124 246,151 229,151" fill="#fff" opacity=".07" />
          {/* sensor array: central main lens + two flank sensors (no face-like layout) */}
          <circle cx="237" cy="137" r="4.6" fill="#04090c" stroke="#28323d" />
          <circle cx="283" cy="137" r="4.6" fill="#04090c" stroke="#28323d" />
          <circle className="sm-led" cx="237" cy="137" r="2" fill="#06b6d4" style={{ animationDelay: '-1.2s' }} />
          <circle className="sm-led" cx="283" cy="137" r="2" fill="#06b6d4" style={{ animationDelay: '-0.6s' }} />
          <circle cx="260" cy="137" r="10" fill="#04090c" stroke="#2f3a46" strokeWidth="1.2" />
          <circle cx="260" cy="137" r="7" fill="#06161d" stroke="#0e7490" strokeWidth=".8" />
          <circle cx="260" cy="137" r="4.2" style={EM_FILL} opacity=".9" />
          <circle cx="260" cy="137" r="9" style={EM_FILL} opacity=".3" filter="url(#sm-glow)" className="sm-led" />
          <circle cx="257.6" cy="134.6" r="1.3" fill="#fff" opacity=".8" />
          <g fill="#3a4552">
            <rect x="246" y="148" width="4" height="1.6" rx=".8" />
            <rect x="256" y="148" width="8" height="1.6" rx=".8" />
            <rect x="270" y="148" width="4" height="1.6" rx=".8" />
          </g>

          {/* emerald light-guides following the lower hull corners */}
          <g fill="none" strokeLinecap="round">
            <path d="M207 150 Q209 165 226 171" style={EM_STROKE} strokeWidth="2.2" />
            <path d="M313 150 Q311 165 294 171" style={EM_STROKE} strokeWidth="2.2" />
            <path d="M207 150 Q209 165 226 171" style={EM_STROKE} strokeWidth="6" strokeOpacity=".45" filter="url(#sm-glow)" className="sm-led" />
            <path d="M313 150 Q311 165 294 171" style={EM_STROKE} strokeWidth="6" strokeOpacity=".45" filter="url(#sm-glow)" className="sm-led" />
          </g>

          {/* GPS puck */}
          <ellipse cx="260" cy="100" rx="18" ry="5.4" fill="url(#sm-cyl)" stroke="#8b97a6" strokeOpacity=".6" strokeWidth=".7" />
          <ellipse cx="260" cy="99" rx="9" ry="2.6" fill="#161b21" />
          <circle className="sm-led" cx="260" cy="98.4" r="1.7" style={EM_FILL} />

          {/* 3-axis gimbal camera */}
          <rect x="252" y="170" width="16" height="13" rx="3" fill="url(#sm-cyl)" stroke="#0b0f14" strokeOpacity=".6" />
          <ellipse cx="237" cy="194" rx="5" ry="10" fill="url(#sm-cyl)" stroke="#0b0f14" strokeOpacity=".6" />
          <ellipse cx="283" cy="194" rx="5" ry="10" fill="url(#sm-cyl)" stroke="#0b0f14" strokeOpacity=".6" />
          <circle cx="260" cy="194" r="20" fill="url(#sm-cam)" stroke="#0b0f14" strokeOpacity=".8" strokeWidth="1.2" />
          <circle cx="260" cy="195" r="14.5" fill="none" style={EM_STROKE} strokeWidth="1.4" opacity=".9" />
          <circle cx="260" cy="195" r="12" fill="#02090c" stroke="#0e7490" strokeWidth="1" />
          <circle cx="260" cy="195" r="9" fill="url(#sm-lens)" />
          <path d="M253 192 Q260 186 267 192" fill="none" style={EM_STROKE} strokeWidth="1" opacity=".7" />
          <circle cx="260" cy="195" r="10" fill="#06b6d4" opacity=".5" filter="url(#sm-glow)" className="sm-led" />
          <circle cx="256" cy="191.5" r="1.8" fill="#fff" opacity=".85" />

          {/* front rotors (closer → larger, drawn last) */}
          <Rotor cx={92} cy={166} r={68} />
          <Rotor cx={428} cy={166} r={68} />

          {/* navigation lights */}
          <circle className="sm-led" cx="92" cy="187" r="3" style={EM_FILL} />
          <circle className="sm-led" cx="92" cy="187" r="7" style={EM_FILL} opacity=".5" filter="url(#sm-glow)" />
          <circle className="sm-led" cx="428" cy="187" r="3" fill="#06b6d4" style={{ animationDelay: '-1.2s' }} />
          <circle className="sm-led" cx="428" cy="187" r="7" fill="#06b6d4" opacity=".5" filter="url(#sm-glow)" style={{ animationDelay: '-1.2s' }} />
        </g>
      </g>
    </svg>
  )
}

function Chip({ className, children, tone }: { className: string; children: string; tone: 'cyan' | 'emerald' }) {
  const dot = tone === 'cyan' ? 'bg-cyan-500 shadow-[0_0_8px_2px_rgb(6_182_212/0.35)]' : 'bg-primary shadow-[0_0_8px_2px_color-mix(in_oklab,var(--primary)_35%,transparent)]'
  return (
    <div
      className={`sm-chip absolute hidden items-center gap-2 rounded-md border border-border bg-background/85 px-2.5 py-1.5 text-[11px] font-medium tracking-wide text-foreground/80 shadow-[0_8px_24px_-8px_rgb(15_23_42/0.22)] backdrop-blur-md lg:flex ${className}`}
    >
      <span className={`size-1.5 rounded-full ${dot}`} />
      {children}
    </div>
  )
}

function DroneScene() {
  return (
    <div aria-hidden className="pointer-events-none fixed inset-0 z-0 overflow-hidden">
      {/* one continuous white canvas with the faintest emerald mist at the horizon */}
      <div className="absolute inset-0 bg-[linear-gradient(180deg,#ffffff_0%,#ffffff_55%,color-mix(in_oklab,var(--primary)_6%,white)_100%)]" />
      <div className="absolute inset-0 bg-[radial-gradient(55%_50%_at_70%_36%,rgb(6_182_212/0.10),transparent_70%),radial-gradient(60%_45%_at_85%_100%,color-mix(in_oklab,var(--primary)_12%,transparent),transparent_70%),radial-gradient(45%_40%_at_10%_0%,color-mix(in_oklab,var(--primary)_6%,transparent),transparent_70%)]" />
      {/* faint technical grid across the whole page, fading out toward the edges */}
      <div className="absolute inset-0 opacity-70 [background-image:linear-gradient(rgb(15_23_42/0.04)_1px,transparent_1px),linear-gradient(90deg,rgb(15_23_42/0.04)_1px,transparent_1px)] [background-size:56px_56px] [mask-image:radial-gradient(80%_70%_at_55%_35%,black,transparent)]" />
      {/* drifting haze */}
      <div className="sm-haze absolute -inset-x-20 top-[14%] h-56 bg-[linear-gradient(to_bottom,transparent,rgb(6_182_212/0.05)_50%,transparent)] [mask-image:linear-gradient(to_right,transparent,black_25%,black_75%,transparent)]" />

      <CityScene />

      {/* low emerald horizon glow */}
      <div className="absolute inset-x-0 bottom-0 h-40 bg-gradient-to-t from-primary/10 to-transparent" />

      {/* Drone: small and subdued on mobile (form stays the priority), hero on desktop */}
      <div className="absolute left-1/2 top-16 w-[210px] -translate-x-1/2 opacity-80 sm:w-[270px] lg:left-auto lg:right-[3%] lg:top-1/2 lg:w-[min(46vw,720px)] lg:-translate-y-[58%] lg:translate-x-0 lg:opacity-100 xl:right-[5%]">
        <div className="sm-fly relative">
          <Drone />
          <Chip tone="cyan" className="bottom-[2%] left-[0%]">
            Road damage · detected
          </Chip>
          <Chip tone="emerald" className="bottom-[16%] right-[0%] [animation-delay:-3s]">
            Waste · detected
          </Chip>
        </div>
      </div>

      {/* legibility veil behind the form on small screens */}
      <div className="absolute inset-0 bg-gradient-to-b from-transparent via-white/50 to-white/80 lg:hidden" />
    </div>
  )
}

export default async function LoginPage({ searchParams }: LoginPageProps) {
  const params = await searchParams
  const nextPath = getSafeAuthRedirectPath(params.next)

  return (
    <div className="sm-login">
      <style>{CSS}</style>
      {/* Full-screen surface: one white canvas for header, form, drone and footer. */}
      <div className="fixed inset-0 z-[60] overflow-y-auto overflow-x-hidden bg-white text-foreground">
        <DroneScene />

        <div className="relative z-10 flex min-h-full flex-col">
          <header className="flex items-center justify-between gap-4 px-5 py-4 sm:px-8 lg:px-[7vw]">
            <Link href="/" className="flex items-center gap-2.5 font-semibold tracking-tight text-foreground">
              <span className="grid size-9 place-items-center rounded-full bg-foreground text-primary shadow-sm">
                <Building2 className="size-[18px]" aria-hidden />
              </span>
              <span>
                SmartMunicipality <span className="font-mono text-[11px] font-medium text-primary">AI</span>
              </span>
            </Link>
            <Link href="/" className="text-sm text-muted-foreground transition-colors hover:text-foreground">
              Back to home
            </Link>
          </header>

          <main className="flex flex-1 items-start justify-center px-4 pb-8 pt-44 sm:px-6 sm:pt-56 lg:items-center lg:justify-start lg:px-[7vw] lg:pb-16 lg:pt-4">
            <div className="sm-auth sm-rise relative w-full max-w-[28rem] before:pointer-events-none before:absolute before:-inset-8 before:-z-10 before:rounded-[2rem] before:bg-[radial-gradient(closest-side,color-mix(in_oklab,var(--primary)_12%,transparent),rgb(6_182_212/0.05)_60%,transparent)] before:blur-xl [&>*]:shadow-[0_1px_2px_rgb(15_23_42/0.05),0_28px_56px_-28px_rgb(15_23_42/0.22)]">
              <AuthCard title="Welcome back" description="Sign in to your municipal operations workspace.">
                {params.error === 'auth-callback' && (
                  <p role="alert" className="text-sm text-destructive">
                    That confirmation or reset link is invalid or expired. Request a new one and try again.
                  </p>
                )}
                <LoginForm nextPath={nextPath} />
                <div className="flex flex-col gap-3 border-t border-border pt-4 text-center text-sm text-muted-foreground">
                  <p>
                    New to SmartMunicipality AI?{' '}
                    <Link href="/sign-up" className="font-medium text-primary underline-offset-4 hover:underline">
                      Create an account
                    </Link>
                  </p>
                </div>
              </AuthCard>
            </div>
          </main>

          <footer className="px-5 py-4 text-center text-xs text-muted-foreground">
            SmartMunicipality AI · Urban intelligence for resilient cities
          </footer>
        </div>
      </div>
    </div>
  )
}
