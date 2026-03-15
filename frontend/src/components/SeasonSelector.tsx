import clsx from 'clsx'

interface SeasonSelectorProps {
  totalSeasons: number
  selected: number[]
  onChange: (seasons: number[]) => void
  /** If true, renders in a compact inline style */
  compact?: boolean
}

export default function SeasonSelector({
  totalSeasons,
  selected,
  onChange,
  compact = false,
}: SeasonSelectorProps) {
  function toggle(season: number) {
    if (selected.includes(season)) {
      onChange(selected.filter((s) => s !== season))
    } else {
      onChange([...selected, season].sort((a, b) => a - b))
    }
  }

  const seasons = Array.from({ length: totalSeasons }, (_, i) => i + 1)

  return (
    <div className={clsx('flex flex-wrap gap-1', compact ? '' : 'mt-2')}>
      {seasons.map((season) => {
        const isSelected = selected.includes(season)
        return (
          <button
            key={season}
            type="button"
            onClick={() => toggle(season)}
            className={clsx(
              'text-xs font-medium rounded px-1.5 py-0.5 border transition-colors',
              compact
                ? isSelected
                  ? 'bg-brand-500 border-brand-500 text-white'
                  : 'bg-transparent border-gray-600 text-gray-500'
                : isSelected
                ? 'bg-brand-500 border-brand-500 text-white'
                : 'bg-gray-800 border-gray-600 text-gray-400 hover:border-gray-400 hover:text-gray-200'
            )}
          >
            S{season}
          </button>
        )
      })}
    </div>
  )
}
