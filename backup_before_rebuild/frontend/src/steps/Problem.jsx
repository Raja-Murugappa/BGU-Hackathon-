import { useState } from 'react'
import { api } from '../api.js'
import { go } from '../App.jsx'
import { Alert, Heading, lakh, useAction } from '../ui.jsx'

export default function Problem({ project, update }) {
  const [text, setText] = useState(project.text)
  const [answers, setAnswers] = useState({})
  const { busy, error, act } = useAction()

  const regenerate = () => act('go', async () => {
    const extra = project.questions.filter((q) => answers[q]?.trim()).map((q) => `${q} ${answers[q].trim()}`)
    const full = [text.trim(), ...extra].join('\n')
    update(await api(`/api/projects/${project.id}/analyse`, { text: full.slice(0, 4000), department: project.department }))
    go(`#/p/${project.id}/requirements`)
  })

  return (
    <>
      <Heading step={1} title="The problem">Edit the statement or answer the Clarifier agent, then make the cards again.</Heading>
      <div className="grid gap-5 lg:grid-cols-2">
        <div className="panel">
          <label className="label">Problem statement</label>
          <textarea className="field h-52" value={text} onChange={(e) => setText(e.target.value)} maxLength={4000} />
          <div className="mt-3 flex gap-2 text-xs text-slate-500">
            <span className="chip bg-slate-100">Budget: {lakh(project.budget_inr_3yr)}</span>
            {project.scale && <span className="chip bg-slate-100">Scale: {project.scale}</span>}
          </div>
        </div>
        <div className="panel">
          <h2 className="h2 mb-2">❓ Clarifier agent asks</h2>
          {project.questions.length === 0 && <p className="text-sm text-slate-500">Nothing is missing.</p>}
          {project.questions.map((q) => (
            <div key={q} className="mb-3">
              <p className="text-sm font-medium">{q}</p>
              <input className="field" placeholder="Your answer (optional)" value={answers[q] || ''} onChange={(e) => setAnswers({ ...answers, [q]: e.target.value })} />
            </div>
          ))}
        </div>
      </div>
      <div className="mt-4 flex flex-wrap items-center gap-3">
        <button className="btn" onClick={regenerate} disabled={!!busy || text.trim().length < 15}>
          {busy ? <><span className="spinner" /> Working...</> : '✨ Make the cards again'}
        </button>
        <span className="text-xs text-amber-700">This replaces the current cards, including your edits.</span>
      </div>
      {error && <div className="mt-3"><Alert>{error}</Alert></div>}
    </>
  )
}
