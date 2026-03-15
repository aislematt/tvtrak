import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { listApi } from '../api/client'
import { useAuthStore } from '../store/auth'
import SeasonSelector from '../components/SeasonSelector'
import type { UserShow } from '../types'

const TMDB_IMAGE_BASE = 'https://image.tmdb.org/t/p/w92'

function thumbnail(show: UserShow['show']): string | null {
  if (!show.poster_url) return null
  if (show.poster_url.startsWith('http')) return show.poster_url
  if (show.poster_url.startsWith('/t/p/')) return `https://image.tmdb.org${show.poster_url}`
  return `${TMDB_IMAGE_BASE}${show.poster_url}`
}

export default function ListPage() {
  const queryClient = useQueryClient()
  const authUser = useAuthStore((s) => s.user)
  const [confirmId, setConfirmId] = useState<number | null>(null)
  // showId -> editing state (null = closed, array = editing)
  const [editingSeasons, setEditingSeasons] = useState<Record<number, number[] | null>>({})

  const { data: shows, isLoading, error } = useQuery({
    queryKey: ['list'],
    queryFn: listApi.getList,
  })

  const removeMutation = useMutation({
    mutationFn: (showId: number) => listApi.removeShow(showId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['list'] })
      setConfirmId(null)
    },
  })

  const updateSeasonsMutation = useMutation({
    mutationFn: ({ showId, seasons }: { showId: number; seasons: number[] }) =>
      listApi.updateSeasons(showId, seasons),
    onSuccess: (_data, variables) => {
      void queryClient.invalidateQueries({ queryKey: ['list'] })
      setEditingSeasons((prev) => {
        const next = { ...prev }
        delete next[variables.showId]
        return next
      })
    },
  })

  function handleRemove(showId: number) {
    if (confirmId === showId) {
      removeMutation.mutate(showId)
    } else {
      setConfirmId(showId)
    }
  }

  function openSeasonsEditor(us: UserShow) {
    setEditingSeasons((prev) => ({ ...prev, [us.show.id]: [...us.seasons_watched] }))
  }

  function closeSeasonsEditor(showId: number) {
    setEditingSeasons((prev) => {
      const next = { ...prev }
      delete next[showId]
      return next
    })
  }

  function handleSaveSeasons(showId: number) {
    const seasons = editingSeasons[showId] ?? []
    updateSeasonsMutation.mutate({ showId, seasons })
  }

  return (
    <div className="min-h-screen py-10 px-4">
      <div className="max-w-2xl mx-auto">
        {/* Header */}
        <div className="flex justify-between items-center mb-8">
          <div>
            <Link to="/" className="text-brand-500 font-bold text-xl">
              TVTrak
            </Link>
            <h1 className="text-2xl font-bold mt-1">My Rankings</h1>
          </div>
          <div className="flex gap-3">
            <Link to="/rank" className="btn-primary text-sm">
              Rank Shows
            </Link>
            <Link to="/search" className="btn-secondary text-sm">
              Add Shows
            </Link>
            {authUser && (
              <Link to={`/u/${authUser.username}`} className="btn-secondary text-sm">
                Public Profile
              </Link>
            )}
          </div>
        </div>

        {isLoading && (
          <div className="space-y-3">
            {[...Array(5)].map((_, i) => (
              <div key={i} className="h-16 bg-gray-800 rounded-xl animate-pulse" />
            ))}
          </div>
        )}

        {error && (
          <p className="text-red-400">Failed to load list: {(error as Error).message}</p>
        )}

        {shows && shows.length === 0 && (
          <div className="text-center py-16">
            <p className="text-gray-400 mb-4">Your list is empty.</p>
            <Link to="/search" className="btn-primary">
              Add some shows
            </Link>
          </div>
        )}

        {shows && shows.length > 0 && (
          <ol className="space-y-2">
            {shows.map((us) => {
              const img = thumbnail(us.show)
              const totalSeasons = us.show.number_of_seasons ?? 0
              const isEditing = us.show.id in editingSeasons
              const editSeasons = editingSeasons[us.show.id] ?? us.seasons_watched

              return (
                <li
                  key={us.show.id}
                  className="flex flex-col bg-gray-900 rounded-xl p-3 border border-gray-800 hover:border-gray-700 transition-colors"
                >
                  <div className="flex items-center gap-4">
                    {/* Rank */}
                    <span className="text-xl font-bold text-gray-500 w-8 text-right shrink-0">
                      {us.rank}
                    </span>

                    {/* Poster thumbnail */}
                    {img ? (
                      <img
                        src={img}
                        alt={us.show.title}
                        className="w-10 h-14 object-cover rounded shrink-0"
                      />
                    ) : (
                      <div className="w-10 h-14 bg-gray-700 rounded shrink-0" />
                    )}

                    {/* Title + ELO + seasons */}
                    <div className="flex-1 min-w-0">
                      <p className="font-semibold truncate">{us.show.title}</p>
                      <p className="text-xs text-gray-500">
                        ELO: {Math.round(us.elo_score)} &middot; {us.comparison_count} comparisons
                      </p>

                      {/* Season badges (read-only display) */}
                      {totalSeasons > 0 && !isEditing && (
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

                    {/* Actions */}
                    <div className="flex flex-col gap-1 items-end shrink-0">
                      {totalSeasons > 0 && !isEditing && (
                        <button
                          onClick={() => openSeasonsEditor(us)}
                          className="text-xs text-gray-500 hover:text-gray-300 transition-colors"
                        >
                          Edit seasons
                        </button>
                      )}
                      <button
                        onClick={() => handleRemove(us.show.id)}
                        disabled={removeMutation.isPending}
                        className={
                          confirmId === us.show.id
                            ? 'text-xs btn-danger py-1 px-2'
                            : 'text-xs text-gray-600 hover:text-red-400 transition-colors'
                        }
                      >
                        {confirmId === us.show.id ? 'Confirm remove' : 'Remove'}
                      </button>
                    </div>
                  </div>

                  {/* Inline season editor */}
                  {isEditing && totalSeasons > 0 && (
                    <div className="mt-3 pt-3 border-t border-gray-800">
                      <p className="text-xs text-gray-400 mb-1">Seasons watched:</p>
                      <SeasonSelector
                        totalSeasons={totalSeasons}
                        selected={editSeasons}
                        onChange={(seasons) =>
                          setEditingSeasons((prev) => ({ ...prev, [us.show.id]: seasons }))
                        }
                      />
                      <div className="flex gap-2 mt-2">
                        <button
                          onClick={() => handleSaveSeasons(us.show.id)}
                          disabled={updateSeasonsMutation.isPending}
                          className="text-xs btn-primary py-1 px-3"
                        >
                          Save
                        </button>
                        <button
                          onClick={() => closeSeasonsEditor(us.show.id)}
                          className="text-xs btn-secondary py-1 px-3"
                        >
                          Cancel
                        </button>
                      </div>
                    </div>
                  )}
                </li>
              )
            })}
          </ol>
        )}
      </div>
    </div>
  )
}
