'use client'

import { useState } from 'react'
import { useRouter } from 'next/navigation'
import { useAuthStore } from '@/store/authStore'
import { Search, ChevronDown, LogOut } from 'lucide-react'
import StatusIndicator from '@/components/StatusIndicator'

export default function TopBar() {
  const { user, logout } = useAuthStore()
  const router = useRouter()
  const [searchQuery, setSearchQuery] = useState('')
  const [showProfile, setShowProfile] = useState(false)

  const handleLogout = () => {
    logout()
    router.push('/login')
  }

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault()
    // Search functionality
    console.log('Searching:', searchQuery)
  }

  return (
    <div className="h-12 bg-teams-purple flex items-center px-4 gap-4">
      {/* Search bar */}
      <form onSubmit={handleSearch} className="flex-1 max-w-xl">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-white/60" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search messages, people, and files"
            className="w-full pl-10 pr-4 py-1.5 bg-white/20 border border-white/20 rounded text-white placeholder-white/60 text-sm focus:outline-none focus:bg-white/30 focus:border-white/40"
          />
        </div>
      </form>

      {/* User profile */}
      <div className="relative">
        <button
          onClick={() => setShowProfile(!showProfile)}
          className="flex items-center gap-2 px-2 py-1 rounded hover:bg-white/10 transition-colors"
        >
          <div className="relative">
            <div className="w-8 h-8 rounded-full bg-white/20 flex items-center justify-center text-white text-sm font-medium">
              {user?.display_name?.charAt(0) || 'U'}
            </div>
            <StatusIndicator status={user?.status || 'available'} size="sm" />
          </div>
          <ChevronDown className="w-3 h-3 text-white/70" />
        </button>

        {/* Profile dropdown */}
        {showProfile && (
          <div className="absolute right-0 top-full mt-1 w-64 bg-white rounded-lg shadow-xl border border-teams-border z-50">
            <div className="p-4 border-b border-teams-border">
              <div className="flex items-center gap-3">
                <div className="relative">
                  <div className="w-10 h-10 rounded-full bg-teams-purple flex items-center justify-center text-white font-medium">
                    {user?.display_name?.charAt(0) || 'U'}
                  </div>
                  <StatusIndicator status={user?.status || 'available'} size="sm" />
                </div>
                <div>
                  <p className="font-medium text-teams-text text-sm">{user?.display_name}</p>
                  <p className="text-xs text-teams-text-secondary">{user?.email}</p>
                </div>
              </div>
            </div>
            <div className="p-2">
              <button
                onClick={handleLogout}
                className="w-full flex items-center gap-2 px-3 py-2 text-sm text-teams-text hover:bg-teams-hover rounded transition-colors"
              >
                <LogOut className="w-4 h-4" />
                Sign out
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
