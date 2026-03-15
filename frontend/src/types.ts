/** TypeScript types matching backend Pydantic schemas. */

export interface User {
  id: number
  email: string
  username: string
  created_at: string
}

export interface Token {
  access_token: string
  token_type: string
}

export interface Show {
  id: number
  title: string
  poster_url: string | null
  overview: string | null
  first_air_date: string | null
  genres: string[] | null
  number_of_seasons: number | null
}

export interface UserShow {
  show: Show
  elo_score: number
  comparison_count: number
  seasons_watched: number[]
  rank: number
}

export interface Matchup {
  show_a: Show & { elo_score: number }
  show_b: Show & { elo_score: number }
}

export interface ChoiceResult {
  winner: UserShow
  loser: UserShow
}

export interface PublicUser {
  id: number
  username: string
  created_at: string
}

export interface PublicProfile {
  user: PublicUser
  shows: UserShow[]
}

export interface ListStats {
  total_shows: number
  total_comparisons: number
  possible_pairs: number
  completion_pct: number
}

export interface UndoResult {
  undone: boolean
  comparisons_remaining: number
}

export interface SkipResult {
  skipped: boolean
}
