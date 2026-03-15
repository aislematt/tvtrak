import clsx from 'clsx'
import type { Show } from '../types'

const TMDB_IMAGE_BASE = 'https://image.tmdb.org/t/p/w300'

interface ShowCardProps {
  show: Show
  onClick?: () => void
  /** Highlight state after a choice (winner glows, loser dims) */
  animationState?: 'winner' | 'loser' | 'none'
  className?: string
}

function posterUrl(show: Show): string | null {
  if (!show.poster_url) return null
  // poster_url stored as /t/p/w300/xyz.jpg  OR  /xyz.jpg
  if (show.poster_url.startsWith('http')) return show.poster_url
  if (show.poster_url.startsWith('/t/p/')) {
    return `https://image.tmdb.org${show.poster_url}`
  }
  return `${TMDB_IMAGE_BASE}${show.poster_url}`
}

function releaseYear(show: Show): string {
  if (!show.first_air_date) return ''
  return show.first_air_date.slice(0, 4)
}

export default function ShowCard({
  show,
  onClick,
  animationState = 'none',
  className,
}: ShowCardProps) {
  const imgSrc = posterUrl(show)

  return (
    <div
      role={onClick ? 'button' : undefined}
      tabIndex={onClick ? 0 : undefined}
      onClick={onClick}
      onKeyDown={onClick ? (e) => e.key === 'Enter' && onClick() : undefined}
      className={clsx(
        'relative group rounded-xl overflow-hidden bg-gray-800 select-none',
        onClick && 'cursor-pointer',
        animationState === 'winner' && 'animate-glow ring-2 ring-brand-500',
        animationState === 'loser' && 'animate-dim',
        className
      )}
    >
      {/* Poster */}
      {imgSrc ? (
        <img
          src={imgSrc}
          alt={show.title}
          className="w-full aspect-[2/3] object-cover"
          loading="lazy"
        />
      ) : (
        <div className="w-full aspect-[2/3] bg-gray-700 flex items-center justify-center">
          <span className="text-gray-500 text-sm text-center px-4">{show.title}</span>
        </div>
      )}

      {/* Hover overlay */}
      {onClick && (
        <div className="absolute inset-0 bg-black/0 group-hover:bg-black/40 transition-colors duration-200 flex items-end">
          <div className="p-3 translate-y-full group-hover:translate-y-0 transition-transform duration-200 w-full">
            {show.overview && (
              <p className="text-xs text-gray-200 line-clamp-3">{show.overview}</p>
            )}
          </div>
        </div>
      )}

      {/* Title bar */}
      <div className="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-black/90 to-transparent p-3">
        <h3 className="text-white font-semibold text-sm leading-tight line-clamp-2">
          {show.title}
        </h3>
        {releaseYear(show) && (
          <p className="text-gray-400 text-xs mt-0.5">{releaseYear(show)}</p>
        )}
      </div>
    </div>
  )
}
