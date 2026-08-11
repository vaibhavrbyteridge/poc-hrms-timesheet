import { create } from 'zustand'

interface User {
  id: string
  email: string
  display_name: string
  status: string
  role: string
  avatar_url?: string
}

interface AuthState {
  token: string | null
  user: User | null
  isAuthenticated: boolean
  setAuth: (token: string, user: User) => void
  logout: () => void
  updateStatus: (status: string) => void
}

export const useAuthStore = create<AuthState>((set) => ({
  token: typeof window !== 'undefined' ? localStorage.getItem('teams_token') : null,
  user: typeof window !== 'undefined' 
    ? JSON.parse(localStorage.getItem('teams_user') || 'null') 
    : null,
  isAuthenticated: typeof window !== 'undefined' ? !!localStorage.getItem('teams_token') : false,

  setAuth: (token: string, user: User) => {
    localStorage.setItem('teams_token', token)
    localStorage.setItem('teams_user', JSON.stringify(user))
    set({ token, user, isAuthenticated: true })
  },

  logout: () => {
    localStorage.removeItem('teams_token')
    localStorage.removeItem('teams_user')
    set({ token: null, user: null, isAuthenticated: false })
  },

  updateStatus: (status: string) => {
    set((state) => {
      if (state.user) {
        const updatedUser = { ...state.user, status }
        localStorage.setItem('teams_user', JSON.stringify(updatedUser))
        return { user: updatedUser }
      }
      return state
    })
  },
}))
