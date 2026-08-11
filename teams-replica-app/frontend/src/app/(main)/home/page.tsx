'use client'

import { useEffect, useState } from 'react'
import { useAuthStore } from '@/store/authStore'
import { api } from '@/lib/api'
import { Calendar, MessageSquare, Bell, Users } from 'lucide-react'

export default function HomePage() {
  const { user } = useAuthStore()
  const [stats, setStats] = useState({ messages: 0, notifications: 0, meetings: 0 })

  useEffect(() => {
    loadStats()
  }, [])

  const loadStats = async () => {
    try {
      const [notifRes] = await Promise.all([
        api.get('/api/notifications/count'),
      ])
      setStats(prev => ({ ...prev, notifications: notifRes.data.unread_count }))
    } catch (err) {
      // Silently handle errors for stats
    }
  }

  return (
    <div className="p-6 max-w-4xl mx-auto">
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-teams-text">
          Welcome back, {user?.display_name || 'User'}!
        </h1>
        <p className="text-teams-text-secondary mt-1">
          Here&apos;s what&apos;s happening in your workspace
        </p>
      </div>

      {/* Quick Stats */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
        <div className="teams-card flex items-center gap-4">
          <div className="w-12 h-12 bg-blue-100 rounded-lg flex items-center justify-center">
            <MessageSquare className="w-6 h-6 text-blue-600" />
          </div>
          <div>
            <p className="text-2xl font-bold text-teams-text">{stats.messages}</p>
            <p className="text-sm text-teams-text-secondary">New Messages</p>
          </div>
        </div>

        <div className="teams-card flex items-center gap-4">
          <div className="w-12 h-12 bg-orange-100 rounded-lg flex items-center justify-center">
            <Bell className="w-6 h-6 text-orange-600" />
          </div>
          <div>
            <p className="text-2xl font-bold text-teams-text">{stats.notifications}</p>
            <p className="text-sm text-teams-text-secondary">Notifications</p>
          </div>
        </div>

        <div className="teams-card flex items-center gap-4">
          <div className="w-12 h-12 bg-green-100 rounded-lg flex items-center justify-center">
            <Calendar className="w-6 h-6 text-green-600" />
          </div>
          <div>
            <p className="text-2xl font-bold text-teams-text">{stats.meetings}</p>
            <p className="text-sm text-teams-text-secondary">Upcoming Meetings</p>
          </div>
        </div>
      </div>

      {/* Quick Actions */}
      <div className="teams-card">
        <h2 className="text-lg font-semibold text-teams-text mb-4">Quick Actions</h2>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <a href="/chat" className="flex flex-col items-center p-4 rounded-lg hover:bg-teams-hover transition-colors">
            <MessageSquare className="w-8 h-8 text-teams-purple mb-2" />
            <span className="text-sm text-teams-text">New Chat</span>
          </a>
          <a href="/calendar" className="flex flex-col items-center p-4 rounded-lg hover:bg-teams-hover transition-colors">
            <Calendar className="w-8 h-8 text-teams-purple mb-2" />
            <span className="text-sm text-teams-text">Calendar</span>
          </a>
          <a href="/notifications" className="flex flex-col items-center p-4 rounded-lg hover:bg-teams-hover transition-colors">
            <Bell className="w-8 h-8 text-teams-purple mb-2" />
            <span className="text-sm text-teams-text">Notifications</span>
          </a>
          <a href="/chat" className="flex flex-col items-center p-4 rounded-lg hover:bg-teams-hover transition-colors">
            <Users className="w-8 h-8 text-teams-purple mb-2" />
            <span className="text-sm text-teams-text">Channels</span>
          </a>
        </div>
      </div>
    </div>
  )
}
