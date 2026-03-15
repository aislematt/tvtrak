/**
 * Typed API client for TVTrak.
 * Attaches the JWT from the auth store to every request.
 * On 401, clears the token and redirects to /login.
 */
import type {
  ChoiceResult,
  ListStats,
  Matchup,
  PublicProfile,
  Show,
  SkipResult,
  Token,
  UndoResult,
  User,
  UserShow,
} from '../types'

const BASE_URL = '/api'

// Circular-dep-safe token getter — read from localStorage directly
function getToken(): string | null {
  try {
    const raw = localStorage.getItem('tvtrak-auth')
    if (!raw) return null
    const parsed = JSON.parse(raw) as { state?: { token?: string } }
    return parsed?.state?.token ?? null
  } catch {
    return null
  }
}

function clearAuth(): void {
  localStorage.removeItem('tvtrak-auth')
  window.location.href = '/login'
}

async function request<T>(
  method: string,
  path: string,
  body?: unknown,
  requiresAuth = true
): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
  }

  if (requiresAuth) {
    const token = getToken()
    if (token) {
      headers['Authorization'] = `Bearer ${token}`
    }
  }

  const response = await fetch(`${BASE_URL}${path}`, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  })

  if (response.status === 401 && requiresAuth) {
    clearAuth()
    throw new Error('Unauthorized')
  }

  if (response.status === 204) {
    return undefined as T
  }

  const data = await response.json()

  if (!response.ok) {
    const message =
      typeof data?.detail === 'string'
        ? data.detail
        : JSON.stringify(data?.detail ?? data)
    throw new Error(message)
  }

  return data as T
}

// ---------------------------------------------------------------------------
// Auth
// ---------------------------------------------------------------------------

export const authApi = {
  register: (payload: {
    email: string
    username: string
    password: string
  }): Promise<User> =>
    request<User>('POST', '/auth/register', payload, false),

  login: (payload: { email: string; password: string }): Promise<Token> =>
    request<Token>('POST', '/auth/login', payload, false),
}

// ---------------------------------------------------------------------------
// Shows (TMDB search proxy)
// ---------------------------------------------------------------------------

export const showsApi = {
  search: (q: string): Promise<Show[]> =>
    request<Show[]>('GET', `/shows/search?q=${encodeURIComponent(q)}`),

  popular: (): Promise<Show[]> =>
    request<Show[]>('GET', '/shows/popular'),

  detail: (showId: number): Promise<Show> =>
    request<Show>('GET', `/shows/detail/${showId}`),
}

// ---------------------------------------------------------------------------
// List
// ---------------------------------------------------------------------------

export const listApi = {
  getList: (): Promise<UserShow[]> => request<UserShow[]>('GET', '/list'),

  addShow: (show_id: number, seasons_watched: number[] = []): Promise<UserShow> =>
    request<UserShow>('POST', '/list/add', { show_id, seasons_watched }),

  removeShow: (show_id: number): Promise<void> =>
    request<void>('DELETE', `/list/${show_id}`),

  updateSeasons: (show_id: number, seasons_watched: number[]): Promise<UserShow> =>
    request<UserShow>('PUT', `/list/${show_id}/seasons`, { seasons_watched }),

  getStats: (): Promise<ListStats> =>
    request<ListStats>('GET', '/list/stats'),
}

// ---------------------------------------------------------------------------
// Matchup
// ---------------------------------------------------------------------------

export const matchupApi = {
  getMatchup: (): Promise<Matchup> => request<Matchup>('GET', '/matchup'),

  choose: (winner_show_id: number, loser_show_id: number): Promise<ChoiceResult> =>
    request<ChoiceResult>('POST', '/matchup/choose', {
      winner_show_id,
      loser_show_id,
    }),

  skip: (show_a_id: number, show_b_id: number): Promise<SkipResult> =>
    request<SkipResult>('POST', '/matchup/skip', { show_a_id, show_b_id }),

  undo: (): Promise<UndoResult> =>
    request<UndoResult>('DELETE', '/matchup/undo'),
}

// ---------------------------------------------------------------------------
// Public profiles
// ---------------------------------------------------------------------------

export const publicApi = {
  getProfile: (username: string): Promise<PublicProfile> =>
    request<PublicProfile>('GET', `/u/${username}`, undefined, false),
}
