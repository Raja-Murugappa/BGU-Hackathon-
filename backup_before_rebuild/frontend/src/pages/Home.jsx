import { useState } from 'react'
import { api } from '../api.js'
import { go } from '../App.jsx'
import { Alert, useAction, useApi } from '../ui.jsx'

const FLOW = [
  ['🗣️', 'Problem', 'The officer writes it in plain words'],
  ['🧩', 'Requirements', 'AI turns it into cards the officer edits'],
  ['📂', 'Startups', 'Upload their documents'],
  ['🤖', 'Agents', 'Each card becomes an agent goal'],
  ['📊', 'Evidence', 'Every result links to a file'],
  ['✅', 'Decision', 'A human picks the winner'],
]

export default function Home({ ai }) {
  const samples = useApi('/api/samples')
  const projects = useApi('/api/projects')
  const [text, setText] = useState('')
  const [department, setDepartment] = useState('')
  const [loaded, setLoaded] = useState('')
  const { busy, error, act } = useAction()

  const readFile = (file) => file && act('file', async () => {
    setLoaded('')
    const form = new FormData()
    form.append('file', file)
    const result = await api('/api/problem-text', form)
    setText(result.text)
    setLoaded(`${file.name} loaded. Check the text below, then convert it.${result.cut ? ' Only the first 4000 characters were kept.' : ''}`)
  })

  const create = (event) => {
    event.preventDefault()
    act('create', async () => go(`#/p/${(await api('/api/projects', { text, department })).id}/requirements`))
  }
  const openSample = (domain) => act(domain, async () => go(`#/p/${(await api('/api/projects/sample', { domain })).id}/requirements`))
  const remove = (id) => act(id, async () => { await api(`/api/projects/${id}`, undefined, 'DELETE'); projects.reload() })

  return (
    <div className="space-y-6">
      <section className="rounded-3xl bg-gradient-to-br from-slate-900 via-indigo-950 to-indigo-800 p-7 text-white">
        <h1 className="text-3xl font-extrabold tracking-tight md:text-4xl">From a public problem to a proven shortlist</h1>
        <p className="mt-2 max-w-2xl text-indigo-200">AI agents check every startup claim against records and documents. The officer sets the goals and makes the call.</p>
        <div className="mt-6 grid gap-2 sm:grid-cols-3 lg:grid-cols-6">
          {FLOW.map(([icon, title, sub], i) => (
            <div key={title} className="rise relative rounded-2xl bg-white/10 p-3 ring-1 ring-white/10" style={{ animationDelay: `${i * 90}ms` }}>
              <div className="text-2xl">{icon}</div>
              <div className="mt-1 text-sm font-bold">{i + 1}. {title}</div>
              <div className="text-xs text-indigo-200">{sub}</div>
              {i < 5 && <span className="absolute -right-2.5 top-1/2 z-10 hidden -translate-y-1/2 text-indigo-300 lg:block">➜</span>}
            </div>
          ))}
        </div>
      </section>

      {error && <Alert>{error}</Alert>}

      <div className="grid gap-6 lg:grid-cols-3">
        <form onSubmit={create} className="panel space-y-3 lg:col-span-2">
          <h2 className="h2">1. Describe your problem</h2>
          <div>
            <label className="label">Department</label>
            <input className="field" value={department} onChange={(e) => setDepartment(e.target.value)} maxLength={200} placeholder="e.g. Town Transport Undertaking" />
          </div>
          <div>
            <label className="label">Problem statement</label>
            <label className="btn-soft mb-2 w-full cursor-pointer justify-center">
              {busy === 'file' ? <><span className="spinner" /> Reading the file...</> : 'Upload a problem document (PDF, Word, TXT)'}
              <input type="file" accept=".pdf,.docx,.txt,.md" className="hidden" disabled={!!busy}
                onChange={(e) => { readFile(e.target.files[0]); e.target.value = '' }} />
            </label>
            {loaded && <p className="mb-2 text-xs font-semibold text-emerald-700">{loaded}</p>}
            <textarea className="field h-40" required minLength={15} maxLength={4000} value={text} onChange={(e) => setText(e.target.value)}
              placeholder="What is going wrong, how big is it, what you want, your budget and any rules that matter." />
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs text-slate-500">Try an example:</span>
            {samples.data?.map((s) => (
              <button type="button" key={s.domain} className="chip bg-slate-100 text-slate-700 hover:bg-indigo-100"
                onClick={() => { setText(s.text); setDepartment(s.department) }}>{s.label}</button>
            ))}
          </div>
          <button className="btn w-full py-3 text-base" disabled={!!busy}>
            {busy === 'create' ? <><span className="spinner" /> Reading the problem...</> : `✨ Convert to requirements${ai ? ` with ${ai}` : ''}`}
          </button>
          {ai === '' && <p className="text-xs text-amber-700">No AI key yet, so built-in rules will make the cards. Add <code>LLM_API_KEY</code> to <code>backend/.env</code> to use AI (no restart needed; reload this page).</p>}
          {ai && <p className="text-xs text-slate-500">With {ai} on, the problem text and uploaded documents are sent to the {ai === 'Claude' ? 'Anthropic' : ai} API.</p>}
        </form>

        <div className="space-y-6">
          <section className="panel">
            <h2 className="h2 mb-1">Ready-made demos</h2>
            <p className="mb-3 text-xs text-slate-500">Cards and 4 startups already loaded, each hiding a planted problem.</p>
            <div className="space-y-2">
              {samples.data?.map((s) => (
                <button key={s.domain} className="btn-soft w-full justify-between" disabled={!!busy} onClick={() => openSample(s.domain)}>
                  {s.label}<span>{busy === s.domain ? <span className="spinner" /> : '→'}</span>
                </button>
              ))}
              {samples.error && <Alert>{samples.error}</Alert>}
            </div>
          </section>
          {projects.data?.length > 0 && (
            <section className="panel">
              <h2 className="h2 mb-2">Your projects</h2>
              <ul className="max-h-72 space-y-2 overflow-y-auto">
                {projects.data.map((p) => (
                  <li key={p.id} className="flex items-start justify-between gap-2 text-sm">
                    <a className="link" href={`#/p/${p.id}/requirements`}>{p.title}</a>
                    <button className="text-xs text-slate-400 hover:text-rose-600" onClick={() => remove(p.id)}>delete</button>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>
      </div>
    </div>
  )
}
