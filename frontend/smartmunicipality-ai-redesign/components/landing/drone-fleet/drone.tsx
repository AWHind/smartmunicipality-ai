import type { CSSProperties } from 'react'
import styles from './drone-fleet.module.css'
import type { DroneConfig } from './fleet-config'

type Rotor = { cx: number; cy: number; rx: number; ry: number; reverse?: boolean }

const REAR_ROTORS: Rotor[] = [
  { cx: 40, cy: 27, rx: 22, ry: 4.4 },
  { cx: 120, cy: 27, rx: 22, ry: 4.4, reverse: true },
]

const FRONT_ROTORS: Rotor[] = [
  { cx: 21, cy: 46, rx: 26, ry: 5.6, reverse: true },
  { cx: 139, cy: 46, rx: 26, ry: 5.6 },
]

function Propeller({ rotor, gid }: { rotor: Rotor; gid: string }) {
  const { cx, cy, rx, ry, reverse } = rotor
  return (
    <g>
      <rect x={cx - 3.5} y={cy} width={7} height={5} rx={1.5} fill={`url(#${gid}-motor)`} />
      <ellipse cx={cx} cy={cy} rx={rx} ry={ry} fill={`url(#${gid}-blur)`} />
      <g transform={`translate(${cx} ${cy}) scale(1 ${ry / rx})`}>
        <g className={reverse ? styles.spinReverse : styles.spin}>
          <rect x={-rx} y={-1.4} width={rx * 2} height={2.8} rx={1.4} fill="#0e1a1d" opacity={0.42} />
          <rect x={-rx * 0.92} y={-1} width={rx * 1.84} height={2} rx={1} fill="#9fb3b5" opacity={0.18} transform="rotate(14)" />
        </g>
      </g>
      <circle cx={cx} cy={cy} r={1.6} fill="#d8e4e3" />
    </g>
  )
}

function Airframe({ gid }: { gid: string }) {
  return (
    <svg className={styles.svg} viewBox="0 0 160 96" aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id={`${gid}-hull`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#4a5f63" />
          <stop offset="0.45" stopColor="#24363a" />
          <stop offset="1" stopColor="#0f1b1e" />
        </linearGradient>
        <linearGradient id={`${gid}-arm`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#3b4e52" />
          <stop offset="1" stopColor="#152226" />
        </linearGradient>
        <linearGradient id={`${gid}-motor`} x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stopColor="#1a2629" />
          <stop offset="0.5" stopColor="#6c8285" />
          <stop offset="1" stopColor="#1a2629" />
        </linearGradient>
        <radialGradient id={`${gid}-blur`}>
          <stop offset="0" stopColor="#e7f2f1" stopOpacity="0.32" />
          <stop offset="0.7" stopColor="#c9dcdb" stopOpacity="0.16" />
          <stop offset="1" stopColor="#c9dcdb" stopOpacity="0" />
        </radialGradient>
        <radialGradient id={`${gid}-lens`}>
          <stop offset="0" stopColor="#bff7f0" />
          <stop offset="0.35" stopColor="#3fcfc4" />
          <stop offset="1" stopColor="#06292b" />
        </radialGradient>
      </defs>

      <path d="M70 42 L40 29 M90 42 L120 29" stroke={`url(#${gid}-arm)`} strokeWidth="4.2" strokeLinecap="round" />
      {REAR_ROTORS.map((rotor) => (
        <Propeller key={rotor.cx} rotor={rotor} gid={gid} />
      ))}

      <path d="M66 58 L61 70 M94 58 L99 70" stroke="#18272a" strokeWidth="2.2" strokeLinecap="round" />
      <path d="M54 70.5 H68 M92 70.5 H106" stroke="#2b3d41" strokeWidth="2.4" strokeLinecap="round" />

      <path d="M56 41 Q80 29 104 41 L110 52 Q80 63 50 52 Z" fill={`url(#${gid}-hull)`} />
      <path d="M60 41.5 Q80 32 100 41.5" stroke="#9fe8df" strokeOpacity="0.55" strokeWidth="1.1" fill="none" />
      <path d="M58 50 Q80 56 102 50" stroke="#168c91" strokeOpacity="0.9" strokeWidth="1.4" fill="none" />
      <ellipse cx="74" cy="38.6" rx="13" ry="2.2" fill="#ffffff" opacity="0.2" />
      <path d="M52 52.5 Q80 63.5 108 52.5" stroke="#5cded2" strokeOpacity="0.35" strokeWidth="2.6" fill="none" strokeLinecap="round" />

      <path d="M66 48 L21 47 M94 48 L139 47" stroke={`url(#${gid}-arm)`} strokeWidth="5" strokeLinecap="round" />
      {FRONT_ROTORS.map((rotor) => (
        <Propeller key={rotor.cx} rotor={rotor} gid={gid} />
      ))}

      <rect x="73" y="54" width="14" height="8" rx="3" fill="#121e21" />
      <circle cx="80" cy="62.5" r="5.4" fill="#0b1517" stroke="#3a4d51" strokeWidth="1" />
      <circle cx="80" cy="62.5" r="3" fill={`url(#${gid}-lens)`} />
      <circle cx="78.8" cy="61.3" r="0.9" fill="#ffffff" opacity="0.85" />

      <circle className={styles.navRed} cx="21" cy="52.5" r="1.9" fill="#ff5a4e" />
      <circle className={styles.navRed} cx="21" cy="52.5" r="4.5" fill="#ff5a4e" opacity="0.25" />
      <circle className={styles.navGreen} cx="139" cy="52.5" r="1.9" fill="#4ef0b2" />
      <circle className={styles.navGreen} cx="139" cy="52.5" r="4.5" fill="#4ef0b2" opacity="0.25" />
      <g className={styles.strobe}>
        <circle cx="80" cy="35.5" r="1.7" fill="#ffffff" />
        <circle cx="80" cy="35.5" r="5" fill="#e9fffb" opacity="0.35" />
      </g>
    </svg>
  )
}

export function Drone({ config, gid }: { config: DroneConfig; gid: string }) {
  const { path, size, duration, delay, tilt, opacity = 1, effects = {}, visibility } = config
  const isPatrol = path[0][0] === path[4][0]
  const style = {
    '--size': `${size}px`,
    '--dur': `${duration}s`,
    '--dur-y': `${(duration * (isPatrol ? 0.61 : 0.47)).toFixed(2)}s`,
    '--ease-x': isPatrol ? 'cubic-bezier(0.37, 0, 0.63, 1)' : 'linear',
    '--delay': `${delay}s`,
    '--tilt': `${tilt}deg`,
    '--opacity': opacity,
    '--bob': `${(3.6 + (size % 9) * 0.3).toFixed(2)}s`,
    '--bank-dur': `${(6.5 + (size % 5) * 0.7).toFixed(2)}s`,
    '--label-delay': `${effects.labelDelay ?? 0}s`,
    ...Object.fromEntries(path.flatMap(([x, y], i) => [[`--x${i}`, x], [`--y${i}`, y]])),
  } as CSSProperties

  const visibilityClass = visibility === 'desktop' ? styles.desktopOnly : visibility === 'tablet' ? styles.tabletUp : ''

  return (
    <div className={`${styles.drone} ${visibilityClass}`} style={style}>
      <div className={styles.lift}>
        <span className={styles.castShadow} />
        <div className={styles.bob}>
          <div className={styles.attitude}>
            <span className={styles.halo} />
            {effects.beam && <span className={styles.beam} />}
            {effects.radar && (
              <span className={styles.radar}>
                <span className={styles.radarCore} />
              </span>
            )}
            {effects.tether && (
              <span className={`${styles.tether} ${effects.tether === 'right' ? styles.tetherRight : styles.tetherLeft}`}>
                <svg className={styles.tetherSvg} viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
                  <path className={styles.tetherLine} d="M100 0 L0 100" vectorEffect="non-scaling-stroke" />
                </svg>
                <span className={styles.target}>
                  <span className={styles.targetLabel}>OBJECT DETECTED</span>
                </span>
              </span>
            )}
            <Airframe gid={gid} />
          </div>
          {effects.label && (
            <span className={styles.label}>
              <span className={styles.labelDot} />
              {effects.label}
            </span>
          )}
        </div>
      </div>
    </div>
  )
}
