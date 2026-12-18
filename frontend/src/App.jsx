import { useEffect, useState } from 'react'
import Problems from './pages/Problems.jsx'
import NewProblem from './pages/NewProblem.jsx'
import Project from './pages/Project.jsx'
import Portal from './pages/Portal.jsx'
import Application from './pages/Application.jsx'
import Catalogue from './pages/Catalogue.jsx'
import Product from './pages/Product.jsx'
import Company from './pages/Company.jsx'
import Startup from './pages/Startup.jsx'
import ProductForm from './pages/ProductForm.jsx'
import Recognition from './pages/Recognition.jsx'
import Hero from './pages/Hero.jsx'
import Records from './pages/Records.jsx'
import AnswerKey from './pages/AnswerKey.jsx'
import { useApi } from './ui.jsx'

export const go = (path) => { window.location.hash = path }

const NAV = [['', 'Problems (officer)'], ['catalogue', 'Catalogue'], ['portal', 'Startup portal'], ['recognition', 'Recognition'],
  ['records', 'Records']]
/* The Answer key is a test page, not part of the product: it has no menu item. Open it at #/answers. */
/* Which menu item a page belongs to, when it is not its own. */
const SECTION = { p: '', new: '', startup: 'portal', apply: 'portal', product: 'catalogue', company: 'catalogue' }

export default function App() {
  const [hash, setHash] = useState(window.location.hash)
  const status = useApi('/api/status')
  useEffect(() => {
    const onChange = () => { setHash(window.location.hash); window.scrollTo(0, 0) }
    window.addEventListener('hashchange', onChange)
    return () => window.removeEventListener('hashchange', onChange)
  }, [])

  const [page = '', a, b, c] = hash.replace(/^#\/?/, '').split('/')
  const section = page in SECTION ? SECTION[page] : page
  let body
  if (page === 'p' && a) body = <Project key={a} pid={a} step={b || 'requirements'} sid={c} />
  else if (page === 'new') body = <NewProblem ai={status.data?.ai} domains={status.data?.domains || []} />
  else if (page === 'catalogue') body = <Catalogue category={a} />
  else if (page === 'product' && a) body = <Product key={a} pid={a} />
  else if (page === 'company' && a) body = <Company key={a} cid={a} />
  else if (page === 'startup' && a && b === 'product' && c) body = <ProductForm key={c} cid={a} pid={c} />
  else if (page === 'startup') body = <Startup key={a || ''} cid={a} />
  else if (page === 'recognition') body = <Recognition />
  else if (page === 'portal') body = <Portal key={a || ''} pid={a} />
  else if (page === 'apply' && a) body = <Application key={a} sid={a} />
  else if (page === 'records') body = <Records />
  else if (page === 'answers') body = <AnswerKey />
  else body = <Problems />

  return (
    <div className="min-h-screen">
      <div className="bg-deep-900 py-0.5 text-center text-xs font-semibold tracking-wide text-sun-200">SAMPLE DATA - FICTIONAL. Companies, records and documents are made up for a demo.</div>
      <header className="border-b-4 border-sun-400 bg-deep-800 text-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-6 gap-y-2 px-6 py-3">
          <a href="#/" className="text-lg font-semibold">Startup<span className="text-sun-400">Bridge</span></a>
          <nav className="flex flex-wrap gap-1 text-sm">
            {NAV.map(([key, label]) => (
              <a key={key} href={`#/${key}`} className={`rounded-lg px-3 py-1.5 ${section === key ? 'bg-sun-400 font-semibold text-deep-900' : 'text-deep-50 hover:bg-deep-700'}`}>{label}</a>
            ))}
          </nav>
        </div>
      </header>
      {page === '' && <Hero />}
      <main className="mx-auto max-w-6xl px-6 py-6">{body}</main>
      <footer className="mx-auto max-w-6xl px-6 pb-6 text-xs text-slate-600"><div className="border-t border-slate-200 pt-4">
        {status.data && (status.data.ai ? `Requirement cards are drafted by ${status.data.ai} (${status.data.model}). ` : 'No AI key: requirement cards are drafted by built-in rules. ')}
        Checks, maths and scores are plain code. The officer makes the final choice.
      </div></footer>
    </div>
  )
}
