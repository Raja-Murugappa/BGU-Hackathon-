import { useState } from 'react'
import { api } from '../api.js'
import { go } from '../App.jsx'
import { Alert, Heading, useAction } from '../ui.jsx'

const EMPTY = { title: '', department: '', domain: 'transport', text: '', budget_lakh: '', scale: '', patent_rule: 'preferred', deadline: '' }

const NEXT = [
  ['Check the cards', 'Edit, add or remove any requirement. The list of documents follows from them.'],
  ['Publish', 'The problem opens on the startup portal and startups send their documents.'],
  ['Run the checks', 'Read the evidence for each startup, then make the final choice.'],
]

export default function NewProblem({ ai, domains }) {
  const [form, setForm] = useState(EMPTY)
  const [loaded, setLoaded] = useState('')
  const { busy, error, act } = useAction()
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value })

  const readFile = (file) => file && act('file', async () => {
    const data = new FormData()
    data.append('file', file)
    const result = await api('/api/problem-text', data)
    setForm((f) => ({ ...f, text: result.text }))
    setLoaded(`Text taken from ${file.name}. Check it before you continue.${result.cut ? ' Only the first 4,000 characters were kept.' : ''}`)
  })
  const create = (e) => {
    e.preventDefault()
    act('create', async () => {
      const { budget_lakh, ...rest } = form
      const made = await api('/api/problems', { ...rest, budget_inr_3yr: Math.round(Number(budget_lakh) * 100000) })
      go(`#/p/${made.id}/requirements`)
    })
  }

  return (
    <>
      <Heading title="Post a new problem">
        {ai ? `${ai} drafts the requirement cards from this text.` : 'Built-in rules draft the requirement cards from this text.'}
        {' '}You can change every card before you publish.
      </Heading>
      {error && <Alert>{error}</Alert>}
      <div className="grid items-start gap-10 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
      <form onSubmit={create} className="grid gap-4">
        <div><label className="label" htmlFor="title">Title</label>
          <input id="title" className="field" required minLength={3} maxLength={120} value={form.title} onChange={set('title')} placeholder="Street light fault alerts for 30 wards" /></div>
        <div className="grid gap-4 sm:grid-cols-2">
          <div><label className="label" htmlFor="dept">Department</label>
            <input id="dept" className="field" maxLength={200} value={form.department} onChange={set('department')} /></div>
          <div><label className="label" htmlFor="domain">Domain</label>
            <select id="domain" className="field" value={form.domain} onChange={set('domain')}>
              {domains.map((d) => <option key={d.key} value={d.key}>{d.label}</option>)}
            </select></div>
        </div>
        <div>
          <label className="label" htmlFor="text">Problem statement</label>
          <textarea id="text" className="field h-44" required minLength={15} maxLength={4000} value={form.text} onChange={set('text')}
            placeholder="What is going wrong, how big it is, what the solution must do, and any rules that apply." />
          <div className="mt-2 flex flex-wrap items-center gap-3 text-sm">
            <label className="btn-plain cursor-pointer">
              {busy === 'file' ? <><span className="spinner" /> Reading...</> : 'Fill from a document (PDF, Word, TXT)'}
              <input type="file" className="hidden" accept=".pdf,.docx,.txt,.md" onChange={(e) => { readFile(e.target.files[0]); e.target.value = '' }} />
            </label>
            {loaded && <span className="text-green-800">{loaded}</span>}
          </div>
        </div>
        <div className="grid gap-4 sm:grid-cols-3">
          <div><label className="label" htmlFor="budget">Budget for 3 years (Rs lakh)</label>
            <input id="budget" className="field" required type="number" min="0.01" step="0.01" value={form.budget_lakh} onChange={set('budget_lakh')} /></div>
          <div><label className="label" htmlFor="scale">Scale</label>
            <input id="scale" className="field" maxLength={80} value={form.scale} onChange={set('scale')} placeholder="200 buses" /></div>
          <div><label className="label" htmlFor="deadline">Deadline</label>
            <input id="deadline" className="field" type="date" value={form.deadline} onChange={set('deadline')} /></div>
        </div>
        <fieldset>
          <legend className="label">Patent</legend>
          <div className="flex gap-6 text-sm">
            {[['required', 'Required'], ['preferred', 'Preferred'], ['not_needed', 'Not needed']].map(([key, label]) => (
              <label key={key} className="flex items-center gap-2"><input type="radio" name="patent" checked={form.patent_rule === key}
                onChange={() => setForm({ ...form, patent_rule: key })} /> {label}</label>
            ))}
          </div>
        </fieldset>
        <div><button className="btn" disabled={!!busy}>{busy === 'create' ? <><span className="spinner" /> Drafting cards...</> : 'Draft requirement cards'}</button></div>
      </form>
      <ol aria-label="What happens next" className="border-t border-deep-900">
        {NEXT.map(([title, text], i) => (
          <li key={title} className="flex gap-5 border-b border-slate-300 py-5">
            <span aria-hidden="true" className="font-display w-10 shrink-0 text-6xl leading-none text-sun-600">{i + 1}</span>
            <div><h2 className="text-lg font-semibold text-deep-900">{title}</h2><p className="small">{text}</p></div>
          </li>
        ))}
      </ol>
      </div>
    </>
  )
}
