'use client'

import { useEffect, useState, useCallback } from 'react'
import { Calendar, Clock, MapPin, Video, Plus, AlertCircle } from 'lucide-react'
import { format, parseISO } from 'date-fns'

interface CalendarEvent {
  id: string
  subject: string
  bodyPreview: string
  start: { dateTime: string }
  end: { dateTime: string }
  location: { displayName: string }
  isAllDay: boolean
  isOnlineMeeting: boolean
}

interface EventFormData {
  title: string
  description: string
  location: string
  start_time: string
  end_time: string
  is_online_meeting: boolean
}

const GRAPH_URL = process.env.NEXT_PUBLIC_GRAPH_URL || 'http://localhost:8001'

export default function CalendarPage() {
  const [events, setEvents] = useState<CalendarEvent[]>([])
  const [loading, setLoading] = useState(true)
  const [showForm, setShowForm] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [successMsg, setSuccessMsg] = useState<string | null>(null)

  const [formData, setFormData] = useState<EventFormData>({
    title: '',
    description: '',
    location: '',
    start_time: '',
    end_time: '',
    is_online_meeting: true,
  })

  const loadEvents = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await fetch(`${GRAPH_URL}/me/events?$top=50`)
      if (!res.ok) throw new Error('Failed to load events')
      const data = await res.json()
      // Sort by start time in descending order (newest first)
      const sortedEvents = (data.value || []).sort((a: CalendarEvent, b: CalendarEvent) => {
        return new Date(b.start.dateTime).getTime() - new Date(a.start.dateTime).getTime()
      })
      setEvents(sortedEvents)
    } catch (err) {
      setError('Failed to load events. Is the mock_graph service running on port 8001?')
      console.error('Failed to load events', err)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadEvents()
  }, [loadEvents])

  const showSuccess = (msg: string) => {
    setSuccessMsg(msg)
    setTimeout(() => setSuccessMsg(null), 3000)
  }

  const openAddForm = () => {
    const now = new Date()
    const startTime = new Date(now.getTime() + 60 * 60 * 1000) // 1 hour from now
    startTime.setMinutes(0, 0, 0) // Round to hour
    const endTime = new Date(startTime.getTime() + 60 * 60 * 1000) // 1 hour duration

    setFormData({
      title: '',
      description: '',
      location: '',
      start_time: format(startTime, "yyyy-MM-dd'T'HH:mm"),
      end_time: format(endTime, "yyyy-MM-dd'T'HH:mm"),
      is_online_meeting: true,
    })
    setShowForm(true)
  }

  const closeForm = () => {
    setShowForm(false)
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)

    try {
      const payload = {
        title: formData.title,
        description: formData.description,
        location: formData.location,
        start_time: new Date(formData.start_time).toISOString(),
        end_time: new Date(formData.end_time).toISOString(),
        is_online_meeting: formData.is_online_meeting,
        attendees: ['user-001', 'user-002'],
        user_id: 'user-001',
      }

      const res = await fetch(`${GRAPH_URL}/admin/events`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      })

      if (!res.ok) throw new Error('Failed to create event')

      closeForm()
      loadEvents()
      showSuccess('Event created successfully!')
    } catch (err) {
      setError('Failed to create event')
      console.error(err)
    }
  }

  const formatEventDate = (dateTime: string) => {
    try {
      return format(parseISO(dateTime), 'MMM d, h:mm a')
    } catch {
      return dateTime
    }
  }

  const formatEventEndTime = (dateTime: string) => {
    try {
      return format(parseISO(dateTime), 'h:mm a')
    } catch {
      return dateTime
    }
  }

  return (
    <div className="p-6 max-w-4xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold text-teams-text flex items-center gap-2">
          <Calendar className="w-6 h-6 text-teams-purple" />
          Calendar
        </h1>
        <button onClick={openAddForm} className="teams-btn-primary flex items-center gap-2">
          <Plus className="w-4 h-4" />
          New Event
        </button>
      </div>

      {/* Success/Error Messages */}
      {successMsg && (
        <div className="mb-4 p-3 bg-green-50 border border-green-200 text-green-700 rounded-lg flex items-center gap-2">
          <span>✓</span> {successMsg}
        </div>
      )}
      {error && (
        <div className="mb-4 p-3 bg-red-50 border border-red-200 text-red-700 rounded-lg flex items-center gap-2">
          <AlertCircle className="w-4 h-4" /> {error}
        </div>
      )}

      {loading ? (
        <div className="text-center py-12 text-teams-text-secondary">
          Loading events...
        </div>
      ) : events.length === 0 ? (
        <div className="teams-card text-center py-12">
          <Calendar className="w-12 h-12 text-teams-text-secondary mx-auto mb-4" />
          <p className="text-teams-text-secondary">No upcoming events</p>
          <p className="text-sm text-teams-text-secondary mt-1">
            Your calendar is clear. Create a new event to get started.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {events.map((event) => (
            <div key={event.id} className="teams-card hover:shadow-md transition-shadow">
              <div className="flex items-start justify-between">
                <div className="flex-1">
                  <h3 className="font-semibold text-teams-text">{event.subject}</h3>
                  {event.bodyPreview && (
                    <p className="text-sm text-teams-text-secondary mt-1">{event.bodyPreview}</p>
                  )}
                  <div className="flex items-center gap-4 mt-2 text-sm text-teams-text-secondary">
                    <span className="flex items-center gap-1">
                      <Clock className="w-4 h-4" />
                      {formatEventDate(event.start.dateTime)} -{' '}
                      {formatEventEndTime(event.end.dateTime)}
                    </span>
                    {event.location?.displayName && (
                      <span className="flex items-center gap-1">
                        <MapPin className="w-4 h-4" />
                        {event.location.displayName}
                      </span>
                    )}
                    {event.isOnlineMeeting && (
                      <span className="flex items-center gap-1 text-teams-purple">
                        <Video className="w-4 h-4" />
                        Online
                      </span>
                    )}
                  </div>
                </div>
                {event.isOnlineMeeting && (
                  <button className="teams-btn-primary text-sm">
                    Join
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Add Event Form Modal */}
      {showForm && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg shadow-xl w-full max-w-md mx-4">
            <div className="p-4 border-b border-teams-border">
              <h2 className="text-lg font-semibold text-teams-text">New Event</h2>
            </div>
            <form onSubmit={handleSubmit} className="p-4 space-y-4">
              <div>
                <label className="block text-sm font-medium text-teams-text mb-1">Title *</label>
                <input
                  type="text"
                  required
                  value={formData.title}
                  onChange={(e) => setFormData({ ...formData, title: e.target.value })}
                  className="w-full px-3 py-2 border border-teams-border rounded-lg focus:outline-none focus:ring-2 focus:ring-teams-purple"
                  placeholder="Meeting title"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-teams-text mb-1">Description</label>
                <textarea
                  value={formData.description}
                  onChange={(e) => setFormData({ ...formData, description: e.target.value })}
                  className="w-full px-3 py-2 border border-teams-border rounded-lg focus:outline-none focus:ring-2 focus:ring-teams-purple"
                  placeholder="Optional description"
                  rows={2}
                />
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-teams-text mb-1">Start Time *</label>
                  <input
                    type="datetime-local"
                    required
                    value={formData.start_time}
                    onChange={(e) => setFormData({ ...formData, start_time: e.target.value })}
                    className="w-full px-3 py-2 border border-teams-border rounded-lg focus:outline-none focus:ring-2 focus:ring-teams-purple"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-teams-text mb-1">End Time *</label>
                  <input
                    type="datetime-local"
                    required
                    value={formData.end_time}
                    onChange={(e) => setFormData({ ...formData, end_time: e.target.value })}
                    className="w-full px-3 py-2 border border-teams-border rounded-lg focus:outline-none focus:ring-2 focus:ring-teams-purple"
                  />
                </div>
              </div>
              <div>
                <label className="block text-sm font-medium text-teams-text mb-1">Location</label>
                <input
                  type="text"
                  value={formData.location}
                  onChange={(e) => setFormData({ ...formData, location: e.target.value })}
                  className="w-full px-3 py-2 border border-teams-border rounded-lg focus:outline-none focus:ring-2 focus:ring-teams-purple"
                  placeholder="Optional location"
                />
              </div>
              <div className="flex items-center gap-2">
                <input
                  type="checkbox"
                  id="is_online_calendar"
                  checked={formData.is_online_meeting}
                  onChange={(e) => setFormData({ ...formData, is_online_meeting: e.target.checked })}
                  className="rounded border-teams-border text-teams-purple focus:ring-teams-purple"
                />
                <label htmlFor="is_online_calendar" className="text-sm text-teams-text">Online meeting</label>
              </div>
              <div className="flex items-center justify-end gap-2 pt-4 border-t border-teams-border">
                <button
                  type="button"
                  onClick={closeForm}
                  className="px-4 py-2 text-sm border border-teams-border rounded-lg hover:bg-teams-hover transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 text-sm bg-teams-purple text-white rounded-lg hover:bg-teams-purple-dark transition-colors"
                >
                  Create Event
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
