import { useEffect, useState } from 'react'
import Problems from './pages/Problems.jsx'
import NewProblem from './pages/NewProblem.jsx'
import Project from './pages/Project.jsx'
import Portal from './pages/Portal.jsx'
import Application from './pages/Application.jsx'
import Records from './pages/Records.jsx'
import AnswerKey from './pages/AnswerKey.jsx'
import { useApi } from './ui.jsx'

export const go = (path) => { window.location.hash = path }

const NAV = [['', 'Problems (officer)'], ['portal', 'Startup portal'], ['records', 'Records'], ['answers', 'Answer key']]

export default function App() {
  const [hash, setHash] = useState(window.location.hash)
  const status = useApi('/api/status')
  useEffect(() => {
    const onChange = () => { setHash(window.location.hash); window.scrollTo(0, 0) }
    window.addEventListener('hashchange', onChange)
    return () => window.removeEventListener('hashchange', onChange)
  }, [])

  const [page = '', a, b, c] = hash.replace(/^#\/?/, '').split('/')
  const section = page === 'p' || page === 'new' ? '' : page === 'apply' ? 'portal' : page
  let body
  if (page === 'p' && a) body = <Project key={a} pid={a} step={b || 'requirements'} sid={c} />
  else if (page === 'new') body = <NewProblem ai={status.data?.ai} domains={status.data?.domains || []} />
  else if (page === 'portal') body = <Portal pid={a} />
  else if (page === 'apply' && a) body = <Application key={a} sid={a} />
  else if (page === 'records') body = <Records />
  else if (page === 'answers') body = <AnswerKey />
  else body = <Problems />

  return (
    <div className="min-h-screen">
      <div className="bg-amber-100 py-0.5 text-center text-xs font-semibold text-amber-900">SAMPLE DATA - FICTIONAL. Companies, records and documents are made up for a demo.</div>
      <header className="bg-navy-800 text-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-6 gap-y-2 px-6 py-3">
          <a href="#/" className="text-lg font-semibold">StartupBridge <span className="font-normal text-navy-100">· startup verification for departments</span></a>
          <nav className="flex flex-wrap gap-1 text-sm">
            {NAV.map(([key, label]) => (
              <a key={key} href={`#/${key}`} className={`rounded px-2 py-1 ${section === key ? 'bg-white text-navy-900' : 'text-navy-50 hover:bg-navy-700'}`}>{label}</a>
            ))}
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-6 py-6">{body}</main>
      <footer className="mx-auto max-w-6xl px-6 pb-6 text-xs text-slate-500">
        {status.data && (status.data.ai ? `Requirement cards are drafted by ${status.data.ai} (${status.data.model}). ` : 'No AI key: requirement cards are drafted by built-in rules. ')}
        Checks, maths and scores are plain code. The officer makes the final choice.
      </footer>
    </div>
  )
}
