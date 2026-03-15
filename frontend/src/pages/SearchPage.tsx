import { useState, useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { showsApi, listApi } from '../api/client'
import { useAuthStore } from '../store/auth'
import ShowCard from '../components/ShowCard'
import SeasonSelector from '../components/SeasonSelector'
import type { Show } from '../types'

const DEBOUNCE_MS = 300

export default function SearchPage() {
  const queryClient = useQueryClient()
  const authUser = useAuthStore((s) => s.user)

  const [inputValue, setInputValue] = useState('')
  const [debouncedQuery, setDebouncedQuery] = useState('')
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  // showId -> selected seasons while the inline selector is open
  const [pendingSeasons, setPendingSeasons] = useState<Record<number, number[] | null>>({})
  // showId -> full show details (fetched on demand to get number_of_seasons)
  const [fullDetails, setFullDetails] = useState<Record<number, Show>>({})
  const [loadingDetail, setLoadingDetail] = useState<Set<number>>(new Set())

  // Debounce input
  useEffect(() => {
    if (timerRef.current) clearTimeout(timerRef.current)
    timerRef.current = setTimeout(() => {
      setDebouncedQuery(inputValue.trim())
    }, DEBOUNCE_MS)
    return () => {
      if (timerRef.current) clearTimeout(timerRef.current)
    }
  }, [inputValue])

  const { data: searchResults, isFetching: isSearchFetching } = useQuery({
    queryKey: ['search', debouncedQuery],
    queryFn: () => showsApi.search(debouncedQuery),
    enabled: debouncedQuery.length >= 1,
  })

  const { data: popularResults, isFetching: isPopularFetching } = useQuery({
    queryKey: ['popular'],
    queryFn: () => showsApi.popular(),
    enabled: debouncedQuery.length === 0,
  })

  const isFetching = debouncedQuery.length >= 1 ? isSearchFetching : isPopularFetching
  const displayResults = debouncedQuery.length >= 1 ? (searchResults ?? []) : (popularResults ?? [])

  // Track which shows are already in the user's list
  const { data: myList } = useQuery({
    queryKey: ['list'],
    queryFn: listApi.getList,
  })
  const myShowIds = new Set((myList ?? []).map((us) => us.show.id))

  const addMutation = useMutation({
    mutationFn: ({ showId, seasons }: { showId: number; seasons: number[] }) =>
      listApi.addShow(showId, seasons),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['list'] })
    },
  })

  const [addedIds, setAddedIds] = useState<Set<number>>(new Set())

  async function handleAddClick(show: Show) {
    // Use cached full details if available, otherwise fetch them
    let fullShow = fullDetails[show.id] ?? show
    if (fullShow.number_of_seasons == null) {
      setLoadingDetail((prev) => new Set(prev).add(show.id))
      try {
        fullShow = await showsApi.detail(show.id)
        setFullDetails((prev) => ({ ...prev, [show.id]: fullShow }))
      } catch {
        fullShow = show
      } finally {
        setLoadingDetail((prev) => { const s = new Set(prev); s.delete(show.id); return s })
      }
    }

    const hasSeasons = fullShow.number_of_seasons != null && fullShow.number_of_seasons > 0
    if (!hasSeasons) {
      addMutation.mutate(
        { showId: show.id, seasons: [] },
        { onSuccess: () => setAddedIds((prev) => new Set(prev).add(show.id)) }
      )
      return
    }
    // Open inline season selector — initialize with empty selection
    setPendingSeasons((prev) => ({ ...prev, [show.id]: [] }))
  }

  function handleConfirmAdd(show: Show) {
    const seasons = pendingSeasons[show.id] ?? []
    addMutation.mutate(
      { showId: show.id, seasons },
      {
        onSuccess: () => {
          setAddedIds((prev) => new Set(prev).add(show.id))
          setPendingSeasons((prev) => {
            const next = { ...prev }
            delete next[show.id]
            return next
          })
        },
      }
    )
  }

  function handleCancelAdd(showId: number) {
    setPendingSeasons((prev) => {
      const next = { ...prev }
      delete next[showId]
      return next
    })
  }

  const inList = (id: number) => myShowIds.has(id) || addedIds.has(id)

  return (
    <div className="min-h-screen py-10 px-4">
      <div className="max-w-4xl mx-auto">
        {/* Header */}
        <div className="flex justify-between items-center mb-8">
          <Link to="/" className="text-brand-500 font-bold text-xl">
            TVTrak
          </Link>
          <Link to="/list" className="text-gray-400 hover:text-white text-sm">
            My List
          </Link>
          {authUser && (
            <Link to={`/u/${authUser.username}`} className="text-gray-400 hover:text-white text-sm">
              Profile
            </Link>
          )}
        </div>

        <h1 className="text-2xl font-bold mb-6">Search TV Shows</h1>

        {/* Search input */}
        <input
          type="search"
          className="input mb-8"
          placeholder="Search for a TV show…"
          value={inputValue}
          onChange={(e) => setInputValue(e.target.value)}
          autoFocus
        />

        {/* Section heading */}
        {debouncedQuery.length === 0 && (
          <h2 className="text-lg font-semibold text-gray-300 mb-4">Popular Shows</h2>
        )}

        {/* Loading indicator */}
        {isFetching && (
          <p className="text-sm text-gray-500 mb-4">
            {debouncedQuery.length >= 1 ? 'Searching…' : 'Loading popular shows…'}
          </p>
        )}

        {/* No results */}
        {searchResults && searchResults.length === 0 && debouncedQuery && !isSearchFetching && (
          <p className="text-gray-400 text-center py-8">No results for "{debouncedQuery}"</p>
        )}

        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-4">
          {displayResults.map((show) => {
            const selectorOpen = show.id in pendingSeasons
            const currentSeasons = pendingSeasons[show.id] ?? []

            const displayShow = fullDetails[show.id] ?? show
          const totalSeasons = displayShow.number_of_seasons ?? 0

          return (
              <div key={show.id} className="flex flex-col gap-2">
                <ShowCard show={show} />

                {/* Inline season selector */}
                {selectorOpen && totalSeasons > 0 && (
                  <div className="bg-gray-800 rounded-lg p-2 border border-gray-700">
                    <p className="text-xs text-gray-400 mb-1">Seasons watched:</p>
                    <SeasonSelector
                      totalSeasons={totalSeasons}
                      selected={currentSeasons}
                      onChange={(seasons) =>
                        setPendingSeasons((prev) => ({ ...prev, [show.id]: seasons }))
                      }
                      compact
                    />
                    <div className="flex gap-1 mt-2">
                      <button
                        onClick={() => handleConfirmAdd(show)}
                        disabled={addMutation.isPending}
                        className="text-xs btn-primary py-1 px-2 flex-1"
                      >
                        Add
                      </button>
                      <button
                        onClick={() => handleCancelAdd(show.id)}
                        className="text-xs btn-secondary py-1 px-2"
                      >
                        Cancel
                      </button>
                    </div>
                  </div>
                )}

                {/* Add / In list button */}
                {!selectorOpen && (
                  <button
                    onClick={() => void handleAddClick(show)}
                    disabled={inList(show.id) || addMutation.isPending || loadingDetail.has(show.id)}
                    className={
                      inList(show.id)
                        ? 'text-xs text-gray-500 py-1 px-2 rounded border border-gray-700 cursor-default'
                        : 'text-xs btn-primary py-1 px-2'
                    }
                  >
                    {loadingDetail.has(show.id) ? '…' : inList(show.id) ? 'In your list' : '+ Add to list'}
                  </button>
                )}
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
