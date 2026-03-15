import { useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { publicApi } from '../api/client'
import { useAuthStore } from '../store/auth'

const TMDB_IMAGE_BASE = 'https://image.tmdb.org/t/p/w92'

function thumbnail(posterUrl: string | null): string | null {
  if (!posterUrl) return null
  if (posterUrl.startsWith('http')) return posterUrl
  if (posterUrl.startsWith('/t/p/')) return `https://image.tmdb.org${posterUrl}`
  return `${TMDB_IMAGE_BASE}${posterUrl}`
}

export default function ProfilePage() {
  const { username } = useParams<{ username: string }>()
  const authUser = useAuthStore((s) => s.user)
  const [copied, setCopied] = useState(false)

  const { data, isLoading, error } = useQuery({
    queryKey: ['profile', username],
    queryFn: () => publicApi.getProfile(username!),
    enabled: !!username,
  })

  async function handleShare() {
    const url = window.location.href
    if (navigator.share) {
      try {
        await navigator.share({ title: `${username}'s TV Rankings`, url })
        return
      } catch {
        // fall through to clipboard
      }
    }
    await navigator.clipboard.writeText(url)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  const isOwnProfile = authUser?.username === username

  return (
    <div className="min-h-screen py-10 px-4">
      <div className="max-w-2xl mx-auto">
        <div className="flex justify-between items-center mb-8">
          <Link to="/" className="text-brand-500 font-bold text-xl">
            TVTrak
          </Link>
          {isOwnProfile && (
            <div className="flex gap-3">
              <Link to="/rank" className="btn-primary text-sm">
                Rank Shows
              </Link>
              <Link to="/list" className="btn-secondary text-sm">
                Edit List
              </Link>
            </div>
          )}
        </div>

        {isLoading && (
          <div className="space-y-3 animate-pulse">
            <div className="h-8 bg-gray-800 rounded w-48" />
            {[...Array(5)].map((_, i) => (
              <div key={i} className="h-16 bg-gray-800 rounded-xl" />
            ))}
          </div>
        )}

        {error && (
          <p className="text-red-400">
            {(error as Error).message === 'Not Found' || (error as Error).message.includes('404')
              ? `User "${username}" not found`
              : `Error: ${(error as Error).message}`}
          </p>
        )}

        {data && (
          <>
            <div className="flex justify-between items-start mb-6">
              <div>
                <h1 className="text-2xl font-bold">{data.user.username}'s Rankings</h1>
                <p className="text-gray-500 text-sm mt-1">
                  {data.shows.length} show{data.shows.length !== 1 ? 's' : ''} ranked
                </p>
              </div>
              <button
                onClick={() => void handleShare()}
                className="btn-secondary text-sm min-w-[80px]"
              >
                {copied ? 'Copied!' : 'Share'}
              </button>
            </div>

            {data.shows.length === 0 ? (
              <p className="text-gray-400 text-center py-12">
                {data.user.username} hasn't ranked any shows yet.
              </p>
            ) : (
              <ol className="space-y-2">
                {data.shows.map((us) => {
                  const img = thumbnail(us.show.poster_url)
                  const totalSeasons = us.show.number_of_seasons ?? 0
                  return (
                    <li
                      key={us.show.id}
                      className="flex items-center gap-4 bg-gray-900 rounded-xl p-3 border border-gray-800"
                    >
                      <span className="text-xl font-bold text-gray-500 w-8 text-right shrink-0">
                        {us.rank}
                      </span>
                      {img ? (
                        <img
                          src={img}
                          alt={us.show.title}
                          className="w-10 h-14 object-cover rounded shrink-0"
                        />
                      ) : (
                        <div className="w-10 h-14 bg-gray-700 rounded shrink-0" />
                      )}
                      <div className="flex-1 min-w-0">
                        <p className="font-semibold truncate">{us.show.title}</p>
                        <p className="text-xs text-gray-500">
                          ELO: {Math.round(us.elo_score)}
                        </p>
                        {totalSeasons > 0 && (
                          <div className="flex flex-wrap gap-1 mt-1">
                            {Array.from({ length: totalSeasons }, (_, i) => i + 1).map((s) => (
                              <span
                                key={s}
                                className={
                                  us.seasons_watched.includes(s)
                                    ? 'text-xs font-medium rounded px-1.5 py-0.5 bg-brand-500 text-white'
                                    : 'text-xs font-medium rounded px-1.5 py-0.5 bg-gray-800 text-gray-600 border border-gray-700'
                                }
                              >
                                S{s}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    </li>
                  )
                })}
              </ol>
            )}
          </>
        )}
      </div>
    </div>
  )
}
