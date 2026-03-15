import { useState } from 'react'
import clsx from 'clsx'
import { AnimatePresence, motion } from 'framer-motion'
import type { Matchup } from '../types'
import ShowCard from './ShowCard'

interface MatchupCardProps {
  matchup: Matchup
  onChoice: (winnerId: number, loserId: number) => void
  onSkip: (showAId: number, showBId: number) => void
  isLoading?: boolean
}

type AnimState = { winner: number | null; loser: number | null }

const cardVariants = {
  enterLeft: { x: -80, opacity: 0 },
  enterRight: { x: 80, opacity: 0 },
  center: { x: 0, opacity: 1 },
  exitLeft: { x: -60, opacity: 0 },
  exitRight: { x: 60, opacity: 0 },
}

export default function MatchupCard({
  matchup,
  onChoice,
  onSkip,
  isLoading = false,
}: MatchupCardProps) {
  const [anim, setAnim] = useState<AnimState>({ winner: null, loser: null })

  function handleChoice(winnerId: number, loserId: number) {
    setAnim({ winner: winnerId, loser: loserId })
    // Brief flash, then propagate
    setTimeout(() => {
      setAnim({ winner: null, loser: null })
      onChoice(winnerId, loserId)
    }, 450)
  }

  if (isLoading) {
    return (
      <div className="flex flex-col sm:flex-row gap-4 w-full max-w-3xl mx-auto animate-pulse">
        <div className="flex-1 bg-gray-800 rounded-xl aspect-[2/3]" />
        <div className="flex-1 bg-gray-800 rounded-xl aspect-[2/3]" />
      </div>
    )
  }

  const { show_a, show_b } = matchup
  const pairKey = `${show_a.id}-${show_b.id}`

  return (
    <div className="flex flex-col items-center gap-6 w-full max-w-3xl mx-auto">
      <h2 className="text-2xl font-bold text-gray-100 text-center">
        Which do you prefer?
      </h2>

      <div className="flex flex-col sm:flex-row gap-4 w-full">
        <AnimatePresence mode="wait" initial={false}>
          <motion.div
            key={`${pairKey}-a`}
            className="flex-1"
            initial="enterLeft"
            animate={
              anim.winner === show_a.id
                ? { scale: 1.05, filter: 'drop-shadow(0 0 16px rgb(99 102 241 / 0.7))' }
                : anim.loser === show_a.id
                ? { opacity: 0.7, y: 6 }
                : 'center'
            }
            exit="exitLeft"
            variants={cardVariants}
            transition={{ type: 'spring', stiffness: 300, damping: 28 }}
          >
            <ShowCard
              show={show_a}
              onClick={() => handleChoice(show_a.id, show_b.id)}
              animationState={
                anim.winner === show_a.id
                  ? 'winner'
                  : anim.loser === show_a.id
                  ? 'loser'
                  : 'none'
              }
            />
          </motion.div>
        </AnimatePresence>

        <div className="flex sm:hidden items-center justify-center">
          <span className="text-gray-500 font-bold text-lg">VS</span>
        </div>

        <div className="hidden sm:flex flex-col items-center justify-center px-2">
          <span className="text-gray-500 font-bold text-xl">VS</span>
        </div>

        <AnimatePresence mode="wait" initial={false}>
          <motion.div
            key={`${pairKey}-b`}
            className="flex-1"
            initial="enterRight"
            animate={
              anim.winner === show_b.id
                ? { scale: 1.05, filter: 'drop-shadow(0 0 16px rgb(99 102 241 / 0.7))' }
                : anim.loser === show_b.id
                ? { opacity: 0.7, y: 6 }
                : 'center'
            }
            exit="exitRight"
            variants={cardVariants}
            transition={{ type: 'spring', stiffness: 300, damping: 28 }}
          >
            <ShowCard
              show={show_b}
              onClick={() => handleChoice(show_b.id, show_a.id)}
              animationState={
                anim.winner === show_b.id
                  ? 'winner'
                  : anim.loser === show_b.id
                  ? 'loser'
                  : 'none'
              }
            />
          </motion.div>
        </AnimatePresence>
      </div>

      <button
        onClick={() => onSkip(show_a.id, show_b.id)}
        className={clsx(
          'text-sm text-gray-500 hover:text-gray-300 transition-colors underline underline-offset-2',
          anim.winner !== null && 'pointer-events-none opacity-0'
        )}
      >
        Skip this pair
      </button>
    </div>
  )
}
