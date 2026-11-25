'use client'

import { useEffect, useId, useRef, useState, type CSSProperties } from 'react'
import { Drone } from './drone'
import styles from './drone-fleet.module.css'
import { FLEET } from './fleet-config'

type DroneLayerProps = {
  section: keyof typeof FLEET
  elevated?: boolean
}

export function DroneLayer({ section, elevated = false }: DroneLayerProps) {
  const { tone, drones, markers = [] } = FLEET[section]
  const ref = useRef<HTMLDivElement>(null)
  const [paused, setPaused] = useState(true)
  const gidBase = useId().replace(/[^a-zA-Z0-9_-]/g, '')

  useEffect(() => {
    const node = ref.current
    if (!node) return
    const observer = new IntersectionObserver(([entry]) => setPaused(!entry.isIntersecting), { rootMargin: '120px 0px' })
    observer.observe(node)
    return () => observer.disconnect()
  }, [])

  return (
    <div ref={ref} className={`${styles.layer} ${styles[tone]} ${elevated ? styles.elevated : ''}`} data-paused={paused} aria-hidden="true">
      {markers.map(({ x, y, label, delay = 0 }) => (
        <span
          key={`${x}-${y}`}
          className={`${styles.marker} ${styles.desktopOnly}`}
          style={{ '--mx': x, '--my': y, '--ping-delay': `${delay}s` } as CSSProperties}
        >
          <span className={styles.markerDot} />
          {label && <span className={styles.markerLabel}>{label}</span>}
        </span>
      ))}
      {drones.map((drone) => (
        <Drone key={drone.id} config={drone} gid={`${gidBase}-${drone.id}`} />
      ))}
    </div>
  )
}
