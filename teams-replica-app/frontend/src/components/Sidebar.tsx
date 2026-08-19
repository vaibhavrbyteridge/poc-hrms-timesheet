'use client'

import { usePathname } from 'next/navigation'
import Link from 'next/link'
import {
  Home, MessageSquare, Calendar, Bell, Video,
  Users, Settings, MoreHorizontal, ClipboardList
} from 'lucide-react'

const navItems = [
  { icon: Home, label: 'Home', href: '/home' },
  { icon: MessageSquare, label: 'Chat', href: '/chat' },
  { icon: Calendar, label: 'Calendar', href: '/calendar' },
  { icon: Bell, label: 'Notifications', href: '/notifications' },
  { icon: Video, label: 'Meetings', href: '/calendar' },
  { icon: Users, label: 'People', href: '/home' },
]

export default function Sidebar() {
  const pathname = usePathname()

  return (
    <div className="w-16 bg-teams-purple flex flex-col items-center py-4 gap-1">
      {/* App icon */}
      <div className="w-10 h-10 rounded-lg bg-white/20 flex items-center justify-center mb-4">
        <svg className="w-6 h-6 text-white" fill="currentColor" viewBox="0 0 24 24">
          <path d="M19.5 3h-15A1.5 1.5 0 003 4.5v15A1.5 1.5 0 004.5 21h15a1.5 1.5 0 001.5-1.5v-15A1.5 1.5 0 0019.5 3z"/>
        </svg>
      </div>

      {/* Navigation items */}
      {navItems.map((item) => {
        const isActive = pathname === item.href ||
          (item.href !== '/home' && pathname?.startsWith(item.href))
        const Icon = item.icon

        return (
          <Link
            key={item.label}
            href={item.href}
            className={`w-12 h-12 rounded-lg flex flex-col items-center justify-center transition-colors group relative ${
              isActive
                ? 'bg-white/20 text-white'
                : 'text-white/70 hover:bg-white/10 hover:text-white'
            }`}
            title={item.label}
          >
            <Icon className="w-5 h-5" />
            <span className="text-[9px] mt-0.5">{item.label}</span>

            {/* Active indicator */}
            {isActive && (
              <div className="absolute left-0 top-1/2 -translate-y-1/2 w-0.5 h-6 bg-white rounded-r" />
            )}
          </Link>
        )
      })}

      {/* Spacer */}
      <div className="flex-1" />

      {/* Admin - Activity Manager */}
      <Link
        href="/admin"
        className={`w-12 h-12 rounded-lg flex flex-col items-center justify-center transition-colors group relative ${
          pathname?.startsWith('/admin')
            ? 'bg-white/20 text-white'
            : 'text-white/70 hover:bg-white/10 hover:text-white'
        }`}
        title="Activity Manager"
      >
        <ClipboardList className="w-5 h-5" />
        <span className="text-[9px] mt-0.5">Admin</span>
        {pathname?.startsWith('/admin') && (
          <div className="absolute left-0 top-1/2 -translate-y-1/2 w-0.5 h-6 bg-white rounded-r" />
        )}
      </Link>

      {/* Bottom items */}
      <Link
        href="/home"
        className="w-12 h-12 rounded-lg flex items-center justify-center text-white/70 hover:bg-white/10 hover:text-white transition-colors"
        title="Settings"
      >
        <Settings className="w-5 h-5" />
      </Link>
    </div>
  )
}
