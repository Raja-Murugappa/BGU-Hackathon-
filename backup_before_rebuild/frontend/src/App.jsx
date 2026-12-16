import { useEffect, useState } from 'react'
import Home from './pages/Home.jsx'
import Project from './pages/Project.jsx'
import AnswerKey from './pages/AnswerKey.jsx'
import { useApi } from './ui.jsx'

export const go = (path) => { window.location.hash = path }

export default function App() {
  const [hash, setHash] = useState(window.location.hash)
  const status = useApi('/api/status')
  useEffect(() => {
    const onChange = () => { setHash(window.location.hash); window.scrollTo(0, 0) }
    window.addEventListener('hashchange', onChange)
    return () => window.removeEventListener('hashchange', onChange)
  }, [])

  // #/  |  #/answers  |  #/p/<project>/<step>/<startup>
  const [page = '', pid, step, sid] = hash.replace(/^#\/?/, '').split('/')

  return (
    <div className="min-h-screen">
      <div className="bg-rose-600 py-1 text-center text-[11px] font-bold tracking-[0.25em] text-white">SAMPLE DATA - FICTIONAL</div>
      <header className="bg-slate-900 text-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-x-4 gap-y-2 px-5 py-3">
          <a href="#/" className="flex items-center gap-2 text-lg font-extrabold tracking-tight">
            <span className="grid h-8 w-8 place-items-center rounded-lg bg-gradient-to-br from-indigo-400 to-fuchsia-500">S</span>
            StartupBridge
          </a>
          <nav className="flex flex-wrap items-center gap-4 text-sm">
            <a href="#/" className="text-slate-300 hover:text-white">New problem</a>
            <a href="#/answers" className="text-slate-300 hover:text-white">Answer key</a>
            {status.data && (
              <span title={status.data.ai ? status.data.model : 'Add LLM_API_KEY to backend/.env to use AI'}
                className={`chip ${status.data.ai ? 'bg-emerald-400/20 text-emerald-200' : 'bg-amber-400/20 text-amber-200'}`}>
                ● {status.data.ai ? `${status.data.ai} key set` : 'Rule-based mode (no AI key)'}
              </span>
            )}
          </nav>
        </div>
      </header>
      {page === 'p' && pid ? <Project key={pid} pid={pid} step={step || 'requirements'} sid={sid} />
        : (
          <main className="mx-auto max-w-7xl px-5 py-6">
            {page === 'answers' ? <AnswerKey /> : <Home ai={status.data?.ai} />}
          </main>
        )}
    </div>
  )
}
