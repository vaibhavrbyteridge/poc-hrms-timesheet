'use client'

import { useState } from 'react'
import { useRouter } from 'next/navigation'
import { useAuthStore } from '@/store/authStore'
import { api } from '@/lib/api'

export default function LoginPage() {
  const [email, setEmail] = useState('alice@contoso.com')
  const [password, setPassword] = useState('password123')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const router = useRouter()
  const { setAuth } = useAuthStore()

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)

    try {
      const response = await api.post('/api/auth/login', { email, password })
      const { access_token, user } = response.data
      setAuth(access_token, user)
      router.push('/home')
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Login failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-teams-purple to-teams-purple-dark">
      <div className="bg-white rounded-lg shadow-xl p-8 w-full max-w-md">
        <div className="text-center mb-8">
          <div className="w-16 h-16 bg-teams-purple rounded-lg mx-auto mb-4 flex items-center justify-center">
            <svg className="w-10 h-10 text-white" fill="currentColor" viewBox="0 0 24 24">
              <path d="M19.5 3h-15A1.5 1.5 0 003 4.5v15A1.5 1.5 0 004.5 21h15a1.5 1.5 0 001.5-1.5v-15A1.5 1.5 0 0019.5 3zm-6 6h3v1.5h-3V9zm-4.5 0h3v1.5h-3V9zm-3 3h3v1.5h-3v-1.5zm4.5 3h-4.5v-1.5h4.5V15zm6-1.5h-4.5v-1.5h4.5V13.5zm0 3h-4.5v-1.5h4.5V15z"/>
            </svg>
          </div>
          <h1 className="text-2xl font-bold text-teams-text">Teams Simulator</h1>
          <p className="text-teams-text-secondary mt-2">Sign in to continue</p>
        </div>

        <form onSubmit={handleLogin} className="space-y-4">
          <div>
            <label htmlFor="email" className="block text-sm font-medium text-teams-text mb-1">
              Email
            </label>
            <input
              id="email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="teams-input"
              placeholder="you@contoso.com"
              required
            />
          </div>

          <div>
            <label htmlFor="password" className="block text-sm font-medium text-teams-text mb-1">
              Password
            </label>
            <input
              id="password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="teams-input"
              placeholder="••••••••"
              required
            />
          </div>

          {error && (
            <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-2 rounded text-sm">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="teams-btn-primary w-full py-3 disabled:opacity-50"
          >
            {loading ? 'Signing in...' : 'Sign In'}
          </button>
        </form>

        <div className="mt-6 text-center">
          <p className="text-xs text-teams-text-secondary">
            Demo accounts: alice@contoso.com, bob@contoso.com, carol@contoso.com
          </p>
          <p className="text-xs text-teams-text-secondary mt-1">
            Password: password123
          </p>
        </div>
      </div>
    </div>
  )
}
