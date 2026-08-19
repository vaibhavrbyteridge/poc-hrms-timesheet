'use client'

import { useEffect, useState, useCallback } from 'react'
import { Calendar, Plus, Trash2, Edit2, Copy, ChevronLeft, ChevronRight, Video, Clock, AlertCircle } from 'lucide-react'
import { format, addDays, subDays, parseISO } from 'date-fns'

interface CalendarEvent {
  id: string
  title: string
  description: string
  location: string
  start_time: string
  end_time: string
  is_online_meeting: boolean
  is_all_day: boolean
  attendees: string[]
  status: string
  user_id: string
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

export default function AdminActivitiesPage() {
  const [events, setEvents] = useState<CalendarEvent[]>([])
  const [loading, setLoading] = useState(true)
  const [selectedDate, setSelectedDate] = useState<Date>(new Date())
  const [showForm, setShowForm] = useState(false)
  const [editingEvent, setEditingEvent] = useState<CalendarEvent | null>(null)
  const [deleteConfirm, setDeleteConfirm] = useState<string | null>(null)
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
      const dateStr = format(selectedDate, 'yyyy-MM-dd')
      const res = await fetch(`${GRAPH_URL}/admin/events?date=${dateStr}`)
      if (!res.ok) throw new Error('Failed to load events')
      const data = await res.json()
      setEvents(data.events || [])
    } catch (err) {
      setError('Failed to load events. Is the mock_graph service running on port 8001?')
      console.error(err)
    } finally {
      setLoading(false)
    }
  }, [selectedDate])

  useEffect(() => {
    loadEvents()
  }, [loadEvents])

  const showSuccess = (msg: string) => {
    setSuccessMsg(msg)
    setTimeout(() => setSuccessMsg(null), 3000)
  }

  const handlePrevDay = () => setSelectedDate(subDays(selectedDate, 1))
  const handleNextDay = () => setSelectedDate(addDays(selectedDate, 1))
  const handleToday = () => setSelectedDate(new Date())

  const openAddForm = () => {
    const dateStr = format(selectedDate, 'yyyy-MM-dd')
    setFormData({
      title: '',
      description: '',
      location: '',
      start_time: `${dateStr}T09:00`,
      end_time: `${dateStr}T10:00`,
      is_online_meeting: true,
    })
    setEditingEvent(null)
    setShowForm(true)
  }

  const openEditForm = (event: CalendarEvent) => {
    setFormData({
      title: event.title,
      description: event.description,
      location: event.location,
      start_time: event.start_time.slice(0, 16), // Format for datetime-local input
      end_time: event.end_time.slice(0, 16),
      is_online_meeting: event.is_online_meeting,
    })
    setEditingEvent(event)
    setShowForm(true)
  }

  const closeForm = () => {
    setShowForm(false)
    setEditingEvent(null)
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

      let res: Response
      if (editingEvent) {
        res = await fetch(`${GRAPH_URL}/admin/events/${editingEvent.id}`, {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        })
      } else {
        res = await fetch(`${GRAPH_URL}/admin/events`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        })
      }

      if (!res.ok) throw new Error('Failed to save event')

      closeForm()
      loadEvents()
      showSuccess(editingEvent ? 'Event updated successfully!' : 'Event created successfully!')
    } catch (err) {
      setError('Failed to save event')
      console.error(err)
    }
  }

  const handleDelete = async (eventId: string) => {
    setError(null)
    try {
      const res = await fetch(`${GRAPH_URL}/admin/events/${eventId}`, {
        method: 'DELETE',
      })
      if (!res.ok) throw new Error('Failed to delete event')

      setDeleteConfirm(null)
      loadEvents()
      showSuccess('Event deleted successfully!')
    } catch (err) {
      setError('Failed to delete event')
      console.error(err)
    }
  }

  const handleCloneTemplates = async () => {
    setError(null)
    try {
      const dateStr = format(selectedDate, 'yyyy-MM-dd')
      const res = await fetch(`${GRAPH_URL}/admin/events/clone-templates`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ target_date: dateStr }),
      })
      if (!res.ok) throw new Error('Failed to clone templates')

      const data = await res.json()
      loadEvents()
      showSuccess(`Created ${data.events_created.length} template events for ${dateStr}`)
    } catch (err) {
      setError('Failed to clone template events')
      console.error(err)
    }
  }

  const formatTime = (isoString: string) => {
    try {
      return format(parseISO(isoString), 'HH:mm')
    } catch {
      return '--:--'
    }
  }

  const getDuration = (start: string, end: string) => {
    try {
      const startDate = parseISO(start)
      const endDate = parseISO(end)
      const diffMin = (endDate.getTime() - startDate.getTime()) / 60000
      if (diffMin < 60) return `${diffMin}min`
      const hours = Math.floor(diffMin / 60)
      const mins = diffMin % 60
      return mins > 0 ? `${hours}h ${mins}min` : `${hours}h`
    } catch {
      return ''
    }
  }

  return (
    <div className="p-6 max-w-4xl mx-auto">
      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold text-teams-text flex items-center gap-2">
          <Calendar className="w-6 h-6 text-teams-purple" />
          Activity Manager
        </h1>
        <button onClick={openAddForm} className="teams-btn-primary flex items-center gap-2">
          <Plus className="w-4 h-4" />
          Add Event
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

      {/* Date Navigation */}
      <div className="teams-card mb-6">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <button
              onClick={handlePrevDay}
              className="p-2 hover:bg-teams-hover rounded-lg transition-colors"
              title="Previous day"
            >
              <ChevronLeft className="w-5 h-5 text-teams-text" />
            </button>
            <div className="text-lg font-semibold text-teams-text min-w-[200px] text-center">
              {format(selectedDate, 'EEEE, MMMM d, yyyy')}
            </div>
            <button
              onClick={handleNextDay}
              className="p-2 hover:bg-teams-hover rounded-lg transition-colors"
              title="Next day"
            >
              <ChevronRight className="w-5 h-5 text-teams-text" />
            </button>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={handleToday}
              className="px-3 py-1.5 text-sm border border-teams-border rounded-lg hover:bg-teams-hover transition-colors"
            >
              Today
            </button>
            <button
              onClick={handleCloneTemplates}
              className="px-3 py-1.5 text-sm bg-teams-purple text-white rounded-lg hover:bg-teams-purple-dark transition-colors flex items-center gap-1"
              title="Add predefined template events for this date"
            >
              <Copy className="w-4 h-4" />
              Add Template Events
            </button>
          </div>
        </div>
      </div>

      {/* Events List */}
      {loading ? (
        <div className="text-center py-12 text-teams-text-secondary">Loading events...</div>
      ) : events.length === 0 ? (
        <div className="teams-card text-center py-12">
          <Calendar className="w-12 h-12 text-teams-text-secondary mx-auto mb-4" />
          <p className="text-teams-text-secondary">No events for this date</p>
          <p className="text-sm text-teams-text-secondary mt-1">
            Click "Add Event" or "Add Template Events" to create events.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {events.map((event) => (
            <div key={event.id} className="teams-card hover:shadow-md transition-shadow">
              <div className="flex items-start justify-between">
                <div className="flex-1">
                  <div className="flex items-center gap-2">
                    <h3 className="font-semibold text-teams-text">{event.title}</h3>
                    {event.is_online_meeting && (
                      <span className="flex items-center gap-1 text-xs text-teams-purple bg-teams-purple/10 px-2 py-0.5 rounded">
                        <Video className="w-3 h-3" />
                        Online
                      </span>
                    )}
                  </div>
                  {event.description && (
                    <p className="text-sm text-teams-text-secondary mt-1">{event.description}</p>
                  )}
                  <div className="flex items-center gap-4 mt-2 text-sm text-teams-text-secondary">
                    <span className="flex items-center gap-1">
                      <Clock className="w-4 h-4" />
                      {formatTime(event.start_time)} - {formatTime(event.end_time)}
                      <span className="text-teams-text-secondary">
                        ({getDuration(event.start_time, event.end_time)})
                      </span>
                    </span>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => openEditForm(event)}
                    className="p-2 hover:bg-teams-hover rounded-lg transition-colors text-teams-text-secondary hover:text-teams-text"
                    title="Edit event"
                  >
                    <Edit2 className="w-4 h-4" />
                  </button>
                  <button
                    onClick={() => setDeleteConfirm(event.id)}
                    className="p-2 hover:bg-red-50 rounded-lg transition-colors text-teams-text-secondary hover:text-red-600"
                    title="Delete event"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>

              {/* Delete Confirmation */}
              {deleteConfirm === event.id && (
                <div className="mt-3 pt-3 border-t border-teams-border">
                  <p className="text-sm text-teams-text mb-2">
                    Are you sure you want to delete "{event.title}"?
                  </p>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => handleDelete(event.id)}
                      className="px-3 py-1.5 text-sm bg-red-600 text-white rounded-lg hover:bg-red-700 transition-colors"
                    >
                      Yes, Delete
                    </button>
                    <button
                      onClick={() => setDeleteConfirm(null)}
                      className="px-3 py-1.5 text-sm border border-teams-border rounded-lg hover:bg-teams-hover transition-colors"
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Add/Edit Form Modal */}
      {showForm && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg shadow-xl w-full max-w-md mx-4">
            <div className="p-4 border-b border-teams-border">
              <h2 className="text-lg font-semibold text-teams-text">
                {editingEvent ? 'Edit Event' : 'Add New Event'}
              </h2>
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
                  id="is_online"
                  checked={formData.is_online_meeting}
                  onChange={(e) => setFormData({ ...formData, is_online_meeting: e.target.checked })}
                  className="rounded border-teams-border text-teams-purple focus:ring-teams-purple"
                />
                <label htmlFor="is_online" className="text-sm text-teams-text">Online meeting</label>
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
                  {editingEvent ? 'Update Event' : 'Create Event'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
