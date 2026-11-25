import {
  BarChart3,
  Construction,
  FileClock,
  LayoutDashboard,
  ListChecks,
  Map,
  Settings,
  Trash2,
  type LucideIcon,
} from 'lucide-react'

export interface NavItem {
  href: string
  label: string
  icon: LucideIcon
}

export const NAV_GROUPS: { label: string; items: NavItem[] }[] = [
  {
    label: 'Overview',
    items: [
      { href: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
      { href: '/dashboard/map', label: 'City Map', icon: Map },
    ],
  },
  {
    label: 'Detection',
    items: [
      { href: '/dashboard/road-damage', label: 'Road Damage', icon: Construction },
      { href: '/dashboard/waste', label: 'Urban Waste', icon: Trash2 },
    ],
  },
  {
    label: 'Operations',
    items: [
      { href: '/dashboard/anomalies', label: 'Review & interventions', icon: ListChecks },
      { href: '/dashboard/history', label: 'History & Reports', icon: FileClock },
      { href: '/dashboard/analytics', label: 'Analytics', icon: BarChart3 },
      { href: '/dashboard/settings', label: 'Settings', icon: Settings },
    ],
  },
]

export const ALL_NAV_ITEMS = NAV_GROUPS.flatMap((g) => g.items)
