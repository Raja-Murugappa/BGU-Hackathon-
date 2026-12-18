import { useEffect, useRef, useState } from 'react'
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
import Login, { Signup } from './pages/Login.jsx'
import { HOME, SIDE, rememberNext, signOut, useUser } from './session.js'
import { Alert, Loading, useApi } from './ui.jsx'

export const go = (path) => { window.location.hash = path }

/* The top menu shows only what the person who is logged in can use. */
const NAV = {
  none: [['catalogue', 'Catalogue'], ['recognition', 'Recognition']],
  government: [['government', 'Problems'], ['catalogue', 'Catalogue'], ['recognition', 'Recognition'], ['records', 'Records']],
  startup: [['startup', 'My company'], ['portal', 'Apply to problems'], ['catalogue', 'Catalogue'], ['recognition', 'Recognition']],
}
/* Which menu item a page belongs to, when it is not its own. */
const SECTION = { p: 'government', new: 'government', product: 'catalogue', company: 'catalogue' }
const WHO = { government: 'government officers', startup: 'startups' }

export default function App() {
  const [hash, setHash] = useState(window.location.hash)
  const status = useApi('/api/status')
  const user = useUser()
  useEffect(() => {
    const onChange = () => { setHash(window.location.hash); window.scrollTo({ top: 0, behavior: 'instant' }) }
    window.addEventListener('hashchange', onChange)
    return () => window.removeEventListener('hashchange', onChange)
  }, [])

  const [page = '', a, b, c] = hash.replace(/^#\/?/, '').split('/')
  const section = page === 'apply' ? (user?.role === 'government' ? 'government' : 'portal') : page in SECTION ? SECTION[page] : page
  const only = (...roles) => (element) => <Guard roles={roles}>{element}</Guard>
  const officer = only('government')
  const startup = only('startup')

  let body = null
  if (page === 'p' && a) body = officer(<Project key={a} pid={a} step={b || 'requirements'} sid={c} />)
  else if (page === 'government') body = officer(<Problems />)
  else if (page === 'new') body = officer(<NewProblem ai={status.data?.ai} domains={status.data?.domains || []} />)
  else if (page === 'records') body = officer(<Records />)
  else if (page === 'startup' && a && b === 'product' && c) body = startup(<ProductForm key={c} cid={a} pid={c} />)
  else if (page === 'startup') body = startup(<Startup key={a || ''} cid={a} />)
  else if (page === 'portal') body = startup(<Portal key={a || ''} pid={a} />)
  else if (page === 'apply' && a) body = only('startup', 'government')(<Application key={a} sid={a} />)
  else if (page === 'login') body = <Login role={a} />
  else if (page === 'signup') body = <Signup />
  else if (page === 'catalogue') body = <Catalogue category={a} />
  else if (page === 'product' && a) body = <Product key={a} pid={a} />
  else if (page === 'company' && a) body = <Company key={a} cid={a} />
  else if (page === 'recognition') body = <Recognition />
  else if (page !== '') body = <Alert tone="amber">There is no page here. <a className="link" href="#/">Go to the home page</a>.</Alert>

  const logout = () => { go('#/'); signOut() }

  return (
    <div className="min-h-screen">
      <header className="border-b border-deep-600 bg-deep-800 text-white md:sticky md:top-0 md:z-20">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-x-6 gap-y-3 px-4 py-4 sm:px-6">
          <a href="#/" className="font-display text-[1.45rem] font-semibold leading-none sm:text-[1.75rem]">Startup<span className="italic text-sun-400">Bridge</span></a>
          <nav className="top-nav order-last flex w-full flex-wrap justify-center gap-x-5 gap-y-1 sm:gap-x-7 xl:order-none xl:w-auto" aria-label="Main">
            {NAV[user?.role || 'none'].map(([key, label]) => (
              <a key={key} href={`#/${key}`} aria-current={section === key ? 'page' : undefined}>{label}</a>
            ))}
          </nav>
          {user ? (
            <div className="flex items-center gap-4">
              <a href={HOME[user.role]} className="top-user hidden text-right leading-tight md:block" title="Open my portal">
                <span className="block max-w-[14rem] truncate text-sm font-medium text-white">{user.name}</span>
                <span className="block text-[10.5px] font-medium uppercase tracking-[0.14em] text-sun-400">{SIDE[user.role]} portal</span>
              </a>
              {user.role === 'government' && <a href="#/new" className="top-cta">Post a problem</a>}
              <button type="button" className="top-quiet" onClick={logout}>Log out</button>
            </div>
          ) : <LoginMenu key={hash} />}
        </div>
      </header>
      {page === '' && <Hero />}
      {body && <main key={`${page}/${a || ''}`} id="content" className="page-in mx-auto max-w-7xl px-4 py-6 sm:px-6">{body}</main>}
    </div>
  )
}

/* The "Log in" button. Pressing it offers the two separate logins. */
function LoginMenu() {
  const [open, setOpen] = useState(false)
  const box = useRef(null)
  useEffect(() => {
    if (!open) return undefined
    const away = (e) => { if (!box.current?.contains(e.target)) setOpen(false) }
    const escape = (e) => { if (e.key === 'Escape') { setOpen(false); box.current?.querySelector('button')?.focus() } }
    document.addEventListener('mousedown', away)
    document.addEventListener('keydown', escape)
    return () => { document.removeEventListener('mousedown', away); document.removeEventListener('keydown', escape) }
  }, [open])
  const choices = [['government', 'Government', 'Officers. Post problems, read applications, make the choice.'],
    ['startup', 'Startup', 'Companies. List products and apply to problems.']]
  return (
    <div ref={box} className="relative" onBlur={(e) => { if (!e.currentTarget.contains(e.relatedTarget)) setOpen(false) }}>
      <button type="button" className="top-cta" aria-haspopup="true" aria-expanded={open} onClick={() => setOpen(!open)}>
        Log in <span aria-hidden="true" className="ml-1">{open ? '▴' : '▾'}</span>
      </button>
      {open && (
        <div className="absolute right-0 top-full z-30 mt-2 w-72 max-w-[calc(100vw-2rem)] border border-slate-300 bg-white text-slate-900 shadow-lg">
          {choices.map(([role, title, text]) => (
            <a key={role} href={`#/login/${role}`} className="block border-b border-slate-200 px-4 py-3 last:border-b-0 hover:bg-deep-50">
              <span className="heading block font-semibold text-deep-900">{title}</span>
              <span className="small block">{text}</span>
            </a>
          ))}
        </div>
      )}
    </div>
  )
}

/* A page for one kind of user. Someone not logged in is sent to that login and brought back here afterwards. */
function Guard({ roles, children }) {
  const user = useUser()
  const [wasLoggedIn] = useState(!!user)
  useEffect(() => {
    if (!user) { rememberNext(window.location.hash, roles[0]); go(`#/login/${roles[0]}`) }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps
  if (!user) {
    return wasLoggedIn
      ? <Alert tone="amber">You have been logged out. <a className="link" href={`#/login/${roles[0]}`}>Log in again</a>.</Alert>
      : <Loading />
  }
  if (!roles.includes(user.role)) {
    return (
      <Alert tone="amber">
        This page is only for {roles.map((r) => WHO[r]).join(' and ')}. You are logged in as {user.name} ({SIDE[user.role].toLowerCase()}).{' '}
        <a className="link" href={HOME[user.role]}>Go to my portal</a> or <a className="link" href={`#/login/${roles[0]}`}>log in as {SIDE[roles[0]].toLowerCase()}</a>.
      </Alert>
    )
  }
  return children
}
