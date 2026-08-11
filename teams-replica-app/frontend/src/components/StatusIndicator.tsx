'use client'

interface StatusIndicatorProps {
  status: string
  size?: 'sm' | 'md' | 'lg'
}

const statusColors: Record<string, string> = {
  available: 'bg-teams-success',
  busy: 'bg-teams-danger',
  away: 'bg-teams-warning',
  offline: 'bg-gray-400',
  dnd: 'bg-teams-danger',
}

const sizeClasses: Record<string, string> = {
  sm: 'w-3 h-3 border-2',
  md: 'w-4 h-4 border-2',
  lg: 'w-5 h-5 border-2',
}

export default function StatusIndicator({ status, size = 'sm' }: StatusIndicatorProps) {
  const colorClass = statusColors[status] || statusColors.offline
  const sizeClass = sizeClasses[size]

  return (
    <div
      className={`absolute -bottom-0.5 -right-0.5 ${sizeClass} ${colorClass} rounded-full border-white`}
      title={status.charAt(0).toUpperCase() + status.slice(1)}
    />
  )
}
