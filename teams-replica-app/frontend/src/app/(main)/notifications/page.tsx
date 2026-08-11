'use client'

import { useEffect, useState } from 'react'
import { api } from '@/lib/api'
import { Bell, Check, CheckCheck, MessageSquare, Calendar as CalIcon, Info } from 'lucide-react'
import { formatDistanceToNow } from 'date-fns'

interface Notification {
  id: string
  title: string
  body: string | null
  notification_type: string
  source: string | null
  is_read: boolean
  created_at: string
}

export default function NotificationsPage() {
  const [notifications, setNotifications] = useState<Notification[]>([])
  const [loading, setLoading] = useState(true)
  const [filter, setFilter] = useState<'all' | 'unread'>('all')

  useEffect(() => {
    loadNotifications()
  }, [filter])

  const loadNotifications = async () => {
    try {
      const res = await api.get('/api/notifications', {
        params: { unread_only: filter === 'unread' },
      })
      setNotifications(res.data)
    } catch (err) {
      console.error('Failed to load notifications', err)
    } finally {
      setLoading(false)
    }
  }

  const markAsRead = async (id: string) => {
    try {
      await api.put(`/api/notifications/${id}/read`)
      setNotifications(prev =>
        prev.map(n => n.id === id ? { ...n, is_read: true } : n)
      )
    } catch (err) {
      console.error('Failed to mark as read', err)
    }
  }

  const markAllRead = async () => {
    try {
      await api.put('/api/notifications/read-all')
      setNotifications(prev => prev.map(n => ({ ...n, is_read: true })))
    } catch (err) {
      console.error('Failed to mark all as read', err)
    }
  }

  const getIcon = (type: string) => {
    switch (type) {
      case 'message': return <MessageSquare className="w-5 h-5 text-blue-500" />
      case 'mention': return <MessageSquare className="w-5 h-5 text-teams-purple" />
      case 'meeting': return <CalIcon className="w-5 h-5 text-green-500" />
      default: return <Info className="w-5 h-5 text-gray-500" />
    }
  }

  return (
    <div className="p-6 max-w-3xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold text-teams-text flex items-center gap-2">
          <Bell className="w-6 h-6 text-teams-purple" />
          Notifications
        </h1>
        <div className="flex items-center gap-3">
          <div className="flex bg-teams-hover rounded-lg p-1">
            <button
              onClick={() => setFilter('all')}
              className={`px-3 py-1 rounded text-sm ${filter === 'all' ? 'bg-white shadow-sm' : ''}`}
            >
              All
            </button>
            <button
              onClick={() => setFilter('unread')}
              className={`px-3 py-1 rounded text-sm ${filter === 'unread' ? 'bg-white shadow-sm' : ''}`}
            >
              Unread
            </button>
          </div>
          <button
            onClick={markAllRead}
            className="teams-btn-secondary text-sm flex items-center gap-1"
          >
            <CheckCheck className="w-4 h-4" />
            Mark all read
          </button>
        </div>
      </div>

      {loading ? (
        <div className="text-center py-12 text-teams-text-secondary">Loading...</div>
      ) : notifications.length === 0 ? (
        <div className="teams-card text-center py-12">
          <Bell className="w-12 h-12 text-teams-text-secondary mx-auto mb-4" />
          <p className="text-teams-text-secondary">No notifications</p>
          <p className="text-sm text-teams-text-secondary mt-1">You&apos;re all caught up!</p>
        </div>
      ) : (
        <div className="space-y-2">
          {notifications.map((notif) => (
            <div
              key={notif.id}
              className={`teams-card flex items-start gap-3 cursor-pointer hover:shadow-md transition-shadow ${
                !notif.is_read ? 'border-l-4 border-l-teams-purple' : ''
              }`}
              onClick={() => !notif.is_read && markAsRead(notif.id)}
            >
              <div className="mt-0.5">{getIcon(notif.notification_type)}</div>
              <div className="flex-1 min-w-0">
                <p className={`text-sm ${!notif.is_read ? 'font-semibold' : ''} text-teams-text`}>
                  {notif.title}
                </p>
                {notif.body && (
                  <p className="text-sm text-teams-text-secondary mt-0.5 truncate">
                    {notif.body}
                  </p>
                )}
                <p className="text-xs text-teams-text-secondary mt-1">
                  {formatDistanceToNow(new Date(notif.created_at), { addSuffix: true })}
                  {notif.source && ` · ${notif.source}`}
                </p>
              </div>
              {!notif.is_read && (
                <div className="w-2 h-2 bg-teams-purple rounded-full mt-2"></div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
