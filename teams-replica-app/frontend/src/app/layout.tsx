import type { Metadata } from 'next'
import './globals.css'

export const metadata: Metadata = {
  title: 'Teams Compatibility Simulator',
  description: 'Local Microsoft Teams development simulator',
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="en">
      <body className="font-segoe antialiased">{children}</body>
    </html>
  )
}
