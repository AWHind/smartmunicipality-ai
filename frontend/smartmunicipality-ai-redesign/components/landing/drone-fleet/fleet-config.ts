type Waypoint = [x: string, y: string]

export type DroneConfig = {
  id: string
  size: number
  duration: number
  delay: number
  tilt: number
  opacity?: number
  /** Five waypoints in container units (cqw / cqh) or px, relative to the section. */
  path: [Waypoint, Waypoint, Waypoint, Waypoint, Waypoint]
  visibility?: 'all' | 'tablet' | 'desktop'
  effects?: {
    beam?: boolean
    radar?: boolean
    label?: string
    labelDelay?: number
    tether?: 'left' | 'right'
  }
}

export type MarkerConfig = { x: string; y: string; label?: string; delay?: number }

export type FleetSection = {
  tone: 'dark' | 'light'
  drones: DroneConfig[]
  markers?: MarkerConfig[]
}

const bottom = (px: number) => `calc(100cqh - ${px}px)`

export const FLEET: Record<'hero' | 'solutions' | 'showcase' | 'workflow' | 'technology' | 'cta', FleetSection> = {
  hero: {
    tone: 'dark',
    drones: [
      {
        id: 'hero-far',
        size: 50,
        duration: 48,
        delay: -8,
        tilt: 4,
        opacity: 0.82,
        path: [['-8cqw', '9cqh'], ['24cqw', '5cqh'], ['52cqw', '11cqh'], ['80cqw', '6cqh'], ['110cqw', '10cqh']],
      },
      {
        id: 'hero-low',
        size: 77,
        duration: 59,
        delay: -25,
        tilt: -5,
        opacity: 0.96,
        path: [['108cqw', '84cqh'], ['78cqw', '80cqh'], ['52cqw', '87cqh'], ['24cqw', '82cqh'], ['-10cqw', '86cqh']],
        effects: { label: 'Live monitoring', labelDelay: 2 },
      },
      {
        id: 'hero-diagonal',
        size: 61,
        duration: 42,
        delay: -13,
        tilt: 6,
        opacity: 0.96,
        visibility: 'desktop',
        path: [['44cqw', '108cqh'], ['58cqw', '74cqh'], ['72cqw', '52cqh'], ['88cqw', '24cqh'], ['106cqw', '-12cqh']],
      },
    ],
    markers: [
      { x: '61cqw', y: '90cqh', label: 'GPS lock', delay: 0.4 },
      { x: '95cqw', y: '44cqh', delay: 1.2 },
    ],
  },
  solutions: {
    tone: 'light',
    drones: [
      {
        id: 'solutions-patrol',
        size: 98,
        duration: 36,
        delay: -6,
        tilt: 4,
        visibility: 'desktop',
        path: [['68cqw', '54px'], ['78cqw', '34px'], ['87cqw', '76px'], ['76cqw', '96px'], ['68cqw', '54px']],
        effects: { beam: true, radar: true, label: 'AI scanning', labelDelay: 1 },
      },
      {
        id: 'solutions-top',
        size: 58,
        duration: 42,
        delay: -20,
        tilt: 5,
        opacity: 0.9,
        path: [['-10cqw', '22px'], ['22cqw', '14px'], ['48cqw', '28px'], ['76cqw', '16px'], ['110cqw', '24px']],
      },
      {
        id: 'solutions-bottom',
        size: 53,
        duration: 50,
        delay: -31,
        tilt: -4,
        opacity: 0.84,
        visibility: 'tablet',
        path: [['110cqw', bottom(58)], ['80cqw', bottom(64)], ['52cqw', bottom(52)], ['20cqw', bottom(60)], ['-10cqw', bottom(54)]],
      },
    ],
    markers: [{ x: '93cqw', y: '168px', label: 'Zone 04', delay: 0.6 }],
  },
  showcase: {
    tone: 'light',
    drones: [
      {
        id: 'showcase-top',
        size: 66,
        duration: 45,
        delay: -4,
        tilt: 4,
        opacity: 0.96,
        path: [['-10cqw', '26px'], ['18cqw', '18px'], ['44cqw', '32px'], ['72cqw', '20px'], ['110cqw', '28px']],
        effects: { label: 'Live monitoring', labelDelay: 4 },
      },
      {
        id: 'showcase-bottom',
        size: 74,
        duration: 53,
        delay: -28,
        tilt: -5,
        opacity: 0.96,
        visibility: 'desktop',
        path: [['110cqw', bottom(70)], ['82cqw', bottom(62)], ['56cqw', bottom(74)], ['28cqw', bottom(64)], ['-10cqw', bottom(70)]],
        effects: { label: 'AI scanning', labelDelay: 6 },
      },
    ],
  },
  workflow: {
    tone: 'light',
    drones: [
      {
        id: 'workflow-patrol',
        size: 106,
        duration: 39,
        delay: -15,
        tilt: -4,
        visibility: 'desktop',
        path: [['64cqw', '60px'], ['75cqw', '34px'], ['86cqw', '70px'], ['77cqw', '104px'], ['64cqw', '60px']],
        effects: { tether: 'left', label: 'Object detected', labelDelay: 3 },
      },
      {
        id: 'workflow-top',
        size: 48,
        duration: 53,
        delay: -38,
        tilt: -4,
        opacity: 0.82,
        path: [['110cqw', '22px'], ['84cqw', '30px'], ['56cqw', '16px'], ['26cqw', '26px'], ['-10cqw', '20px']],
      },
    ],
    markers: [{ x: '56cqw', y: '220px', delay: 0.9 }],
  },
  technology: {
    tone: 'light',
    drones: [
      {
        id: 'technology-patrol',
        size: 84,
        duration: 34,
        delay: -10,
        tilt: 4,
        visibility: 'desktop',
        path: [['6cqw', bottom(190)], ['18cqw', bottom(170)], ['28cqw', bottom(200)], ['14cqw', bottom(176)], ['6cqw', bottom(190)]],
        effects: { beam: true, radar: true, label: 'AI scanning', labelDelay: 5 },
      },
      {
        id: 'technology-top',
        size: 55,
        duration: 39,
        delay: -22,
        tilt: 5,
        opacity: 0.9,
        path: [['-10cqw', '30px'], ['26cqw', '20px'], ['52cqw', '34px'], ['80cqw', '22px'], ['110cqw', '30px']],
      },
    ],
    markers: [{ x: '34cqw', y: bottom(56), label: 'GPS tracking', delay: 1.6 }],
  },
  cta: {
    tone: 'dark',
    drones: [
      {
        id: 'cta-left',
        size: 111,
        duration: 42,
        delay: -7,
        tilt: -4,
        visibility: 'desktop',
        path: [['4cqw', '14cqh'], ['12cqw', '30cqh'], ['7cqw', '46cqh'], ['14cqw', '22cqh'], ['4cqw', '14cqh']],
        effects: { beam: true, radar: true, label: 'Live monitoring', labelDelay: 2 },
      },
      {
        id: 'cta-right',
        size: 92,
        duration: 38,
        delay: -18,
        tilt: 4,
        visibility: 'desktop',
        path: [['80cqw', '18cqh'], ['84cqw', '40cqh'], ['78cqw', '52cqh'], ['83cqw', '26cqh'], ['80cqw', '18cqh']],
        effects: { tether: 'right', label: 'AI scanning', labelDelay: 7 },
      },
    ],
    markers: [
      { x: '20cqw', y: '82cqh', label: 'Sector 12', delay: 0.3 },
      { x: '93cqw', y: '84cqh', delay: 1.1 },
    ],
  },
}
