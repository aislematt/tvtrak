import { Link } from 'react-router-dom'
import { useAuthStore } from '../store/auth'

const steps = [
  {
    number: '1',
    title: 'Add your shows',
    description: 'Search for any TV show and add it to your personal list.',
  },
  {
    number: '2',
    title: 'Compare head-to-head',
    description:
      'Pick the show you prefer from two random picks. No ratings, just gut feeling.',
  },
  {
    number: '3',
    title: 'See your ranked list',
    description:
      'Our ELO algorithm builds your definitive ranked list — share it with friends.',
  },
]

export default function LandingPage() {
  const token = useAuthStore((s) => s.token)
  const authUser = useAuthStore((s) => s.user)

  return (
    <div className="min-h-screen flex flex-col">
      {/* Nav */}
      <nav className="flex justify-between items-center px-6 py-4 border-b border-gray-800">
        <span className="text-xl font-bold text-brand-500">TVTrak</span>
        <div className="flex gap-4">
          {token ? (
            <>
              <Link to="/rank" className="text-gray-300 hover:text-white text-sm">
                Rank
              </Link>
              <Link to="/list" className="text-gray-300 hover:text-white text-sm">
                My List
              </Link>
              {authUser && (
                <Link to={`/u/${authUser.username}`} className="text-gray-300 hover:text-white text-sm">
                  Profile
                </Link>
              )}
            </>
          ) : (
            <>
              <Link to="/login" className="text-gray-300 hover:text-white text-sm">
                Sign in
              </Link>
              <Link to="/register" className="btn-primary text-sm py-1">
                Get started
              </Link>
            </>
          )}
        </div>
      </nav>

      {/* Hero */}
      <section className="flex-1 flex flex-col items-center justify-center text-center px-6 py-20 gap-6">
        <h1 className="text-5xl sm:text-6xl font-extrabold tracking-tight text-white">
          Rank your{' '}
          <span className="text-brand-500">TV shows</span>
        </h1>
        <p className="max-w-lg text-gray-400 text-lg">
          Like Flickchart, but for TV. Compare shows head-to-head and let the ELO algorithm build
          your definitive ranked list.
        </p>
        {token ? (
          <Link to="/rank" className="btn-primary text-base py-3 px-8">
            Start ranking
          </Link>
        ) : (
          <Link to="/register" className="btn-primary text-base py-3 px-8">
            Get started — it's free
          </Link>
        )}
      </section>

      {/* How it works */}
      <section className="px-6 py-20 bg-gray-900/50">
        <div className="max-w-4xl mx-auto">
          <h2 className="text-3xl font-bold text-center mb-12">How it works</h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-8">
            {steps.map((step) => (
              <div key={step.number} className="text-center">
                <div className="w-12 h-12 rounded-full bg-brand-600 text-white text-xl font-bold flex items-center justify-center mx-auto mb-4">
                  {step.number}
                </div>
                <h3 className="font-semibold text-lg mb-2">{step.title}</h3>
                <p className="text-gray-400 text-sm">{step.description}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* CTA footer */}
      <section className="text-center py-16 px-6">
        <h2 className="text-2xl font-bold mb-4">Ready to rank?</h2>
        {token ? (
          <Link to="/search" className="btn-primary">
            Add your first shows
          </Link>
        ) : (
          <Link to="/register" className="btn-primary">
            Create a free account
          </Link>
        )}
      </section>

      <footer className="text-center py-6 text-gray-600 text-xs border-t border-gray-800">
        TVTrak &mdash; powered by TMDB
      </footer>
    </div>
  )
}
