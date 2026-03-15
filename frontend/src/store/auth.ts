import { create } from 'zustand'
import { persist } from 'zustand/middleware'

interface AuthUser {
  id: number
  username: string
}

interface AuthState {
  token: string | null
  user: AuthUser | null
  setToken: (token: string, user: AuthUser) => void
  clearToken: () => void
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      token: null,
      user: null,
      setToken: (token, user) => set({ token, user }),
      clearToken: () => set({ token: null, user: null }),
    }),
    {
      name: 'tvtrak-auth',
      // Only persist token and user, not actions
      partialize: (state) => ({ token: state.token, user: state.user }),
    }
  )
)
