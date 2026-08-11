'use client'

import { useEffect, useState } from 'react'
import { api } from '@/lib/api'
import { Calendar, Clock, MapPin, Video } from 'lucide-react'
import { format } from 'date-fns'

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

export default function CalendarPage() {
  const [events, setEvents] = useState<CalendarEvent[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    loadEvents()
  }, [])

  const loadEvents = async () => {
    try {
      const graphUrl = process.env.NEXT_PUBLIC_GRAPH_URL || 'http://localhost:8001'
      const res = await api.get(`${graphUrl}/me/events`)
      setEvents(res.data.value || [])
    } catch (err) {
      console.error('Failed to load events', err)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="p-6 max-w-4xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold text-teams-text flex items-center gap-2">
          <Calendar className="w-6 h-6 text-teams-purple" />
          Calendar
        </h1>
        <button className="teams-btn-primary">
          + New Event
        </button>
      </div>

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
                      {format(new Date(event.start.dateTime), 'MMM d, h:mm a')} -
                      {format(new Date(event.end.dateTime), 'h:mm a')}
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
    </div>
  )
}
