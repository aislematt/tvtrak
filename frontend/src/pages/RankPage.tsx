import { useState, useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { matchupApi, listApi } from '../api/client'
import { useAuthStore } from '../store/auth'
import MatchupCard from '../components/MatchupCard'

const TOAST_DURATION_MS = 2000

export default function RankPage() {
  const queryClient = useQueryClient()
  const authUser = useAuthStore((s) => s.user)
  const [comparisonCount, setComparisonCount] = useState(0)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)

  // Rank-feedback toast state
  const [toast, setToast] = useState<{ text: string; visible: boolean } | null>(null)
  const toastTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  function showToast(text: string) {
    if (toastTimerRef.current) clearTimeout(toastTimerRef.current)
    setToast({ text, visible: true })
    toastTimerRef.current = setTimeout(() => {
      setToast(null)
    }, TOAST_DURATION_MS)
  }

  useEffect(() => {
    return () => {
      if (toastTimerRef.current) clearTimeout(toastTimerRef.current)
    }
  }, [])

  const {
    data: matchup,
    isLoading,
    error,
    refetch,
  } = useQuery({
    queryKey: ['matchup'],
    queryFn: () => matchupApi.getMatchup(),
    retry: false,
  })

  // Progress stats
  const { data: stats, refetch: refetchStats } = useQuery({
    queryKey: ['listStats'],
    queryFn: listApi.getStats,
    retry: false,
  })

  const chooseMutation = useMutation({
    mutationFn: ({ winnerId, loserId }: { winnerId: number; loserId: number }) =>
      matchupApi.choose(winnerId, loserId),
    onSuccess: (result) => {
      setComparisonCount((c) => c + 1)
      setErrorMsg(null)
      // Show rank feedback toast
      const winnerName = result.winner.show.title
      const winnerRank = result.winner.rank
      showToast(`${winnerName} is now ranked #${winnerRank} on your list`)
      // Invalidate list so rankings update in background
      void queryClient.invalidateQueries({ queryKey: ['list'] })
      void refetchStats()
      void refetch()
    },
    onError: (err: Error) => {
      setErrorMsg(err.message)
    },
  })

  const skipMutation = useMutation({
    mutationFn: ({ showAId, showBId }: { showAId: number; showBId: number }) =>
      matchupApi.skip(showAId, showBId),
    onSuccess: () => {
      setErrorMsg(null)
      void refetch()
    },
    onError: (err: Error) => {
      setErrorMsg(err.message)
    },
  })

  const undoMutation = useMutation({
    mutationFn: () => matchupApi.undo(),
    onSuccess: (result) => {
      setComparisonCount(result.comparisons_remaining)
      setErrorMsg(null)
      void queryClient.invalidateQueries({ queryKey: ['list'] })
      void refetchStats()
      void refetch()
    },
    onError: (err: Error) => {
      setErrorMsg(err.message)
    },
  })

  function handleChoice(winnerId: number, loserId: number) {
    chooseMutation.mutate({ winnerId, loserId })
  }

  function handleSkip(showAId: number, showBId: number) {
    skipMutation.mutate({ showAId, showBId })
  }

  function handleUndo() {
    undoMutation.mutate()
  }

  // Not enough shows
  const is422 =
    error instanceof Error &&
    (error.message.includes('2 shows') || error.message.includes('least 2'))

  if (is422) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center gap-6 p-8">
        <h1 className="text-3xl font-bold">Start ranking</h1>
        <p className="text-gray-400 text-center max-w-sm">
          You need at least 2 shows in your list before you can start comparing. Add some shows
          first!
        </p>
        <Link to="/search" className="btn-primary">
          Add shows
        </Link>
      </div>
    )
  }

  if (error && !is422) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center gap-4 p-8">
        <p className="text-red-400">Failed to load matchup: {(error as Error).message}</p>
        <button onClick={() => void refetch()} className="btn-secondary">
          Retry
        </button>
      </div>
    )
  }

  const possiblePairs = stats?.possible_pairs ?? 0
  const totalComparisons = stats?.total_comparisons ?? 0
  const completionPct = stats?.completion_pct ?? 0

  return (
    <div className="min-h-screen flex flex-col items-center gap-8 py-12 px-4">
      {/* Nav */}
      <nav className="w-full max-w-3xl flex justify-between items-center">
        <Link to="/" className="text-xl font-bold text-brand-500">
          TVTrak
        </Link>
        <div className="flex gap-4">
          <Link to="/list" className="text-gray-400 hover:text-white text-sm">
            My List
          </Link>
          <Link to="/search" className="text-gray-400 hover:text-white text-sm">
            Add Shows
          </Link>
          {authUser && (
            <Link to={`/u/${authUser.username}`} className="text-gray-400 hover:text-white text-sm">
              Profile
            </Link>
          )}
        </div>
      </nav>

      {/* Progress bar */}
      {stats && possiblePairs > 0 && (
        <div className="w-full max-w-3xl">
          <div className="flex justify-between items-center mb-1">
            <span className="text-sm text-gray-400">
              {totalComparisons} comparison{totalComparisons !== 1 ? 's' : ''} &middot; {completionPct}% of pairs ranked
            </span>
            <span className="text-xs text-gray-600">{possiblePairs} total pairs</span>
          </div>
          <div className="h-2 bg-gray-800 rounded-full overflow-hidden">
            <div
              className="h-full bg-brand-500 rounded-full transition-all duration-500"
              style={{ width: `${completionPct}%` }}
            />
          </div>
        </div>
      )}

      {/* Comparison counter (session) */}
      {comparisonCount > 0 && (
        <p className="text-sm text-gray-500">
          {comparisonCount} comparison{comparisonCount !== 1 ? 's' : ''} made this session
        </p>
      )}

      {/* Rank feedback toast */}
      {toast && (
        <div className="w-full max-w-3xl p-3 bg-gray-800 border border-brand-500/50 rounded-lg text-sm text-gray-100 text-center animate-fade-in">
          {toast.text}
        </div>
      )}

      {/* Error banner */}
      {errorMsg && (
        <div className="w-full max-w-3xl p-3 bg-red-900/40 border border-red-700 rounded-lg text-red-300 text-sm">
          {errorMsg}
        </div>
      )}

      {/* Matchup */}
      {matchup ? (
        <MatchupCard
          matchup={matchup}
          onChoice={handleChoice}
          onSkip={handleSkip}
          isLoading={chooseMutation.isPending || skipMutation.isPending}
        />
      ) : isLoading ? (
        <MatchupCard
          matchup={{ show_a: {} as never, show_b: {} as never }}
          onChoice={() => undefined}
          onSkip={() => undefined}
          isLoading
        />
      ) : null}

      {/* Undo button */}
      {comparisonCount > 0 && (
        <button
          onClick={handleUndo}
          disabled={undoMutation.isPending || chooseMutation.isPending}
          className="text-sm text-gray-500 hover:text-gray-300 transition-colors underline underline-offset-2 disabled:opacity-40"
        >
          {undoMutation.isPending ? 'Undoing…' : 'Undo last choice'}
        </button>
      )}
    </div>
  )
}
