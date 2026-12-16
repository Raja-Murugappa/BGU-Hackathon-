import { useState } from 'react'
import { api } from '../api.js'
import { Alert, Heading, NoRun, useAction, useApi } from '../ui.jsx'

export default function Decision({ project, reload }) {
  const run = useApi(`/api/projects/${project.id}/run`)
  if (!run.data) return <NoRun run={run} pid={project.id} />
  return <Choose project={project} run={run.data} saved={() => { run.reload(); reload() }} />
}

function Choose({ project, run: { suggestion, results, choice }, saved }) {
  const [picked, setPicked] = useState(choice?.startup_id || suggestion?.startup_id || results[0]?.startup_id)
  const [note, setNote] = useState(choice?.note || '')
  const { busy, error, act } = useAction()
  const save = () => act('save', async () => { await api(`/api/projects/${project.id}/choice`, { startup_id: picked, note }); saved() })

  return (
    <>
      <Heading step={6} title="The decision">The agents suggest. The officer decides, and the choice is recorded.</Heading>
      {suggestion ? (
        <div className="rise rounded-3xl bg-gradient-to-br from-emerald-700 to-teal-900 p-6 text-white">
          <div className="text-xs font-bold uppercase tracking-widest text-emerald-200">🏆 Recommended</div>
          <div className="text-3xl font-extrabold">{suggestion.company_name}</div>
          <p className="mt-2 max-w-3xl whitespace-pre-line text-emerald-50">{suggestion.reason}</p>
        </div>
      ) : <Alert>No startup passes every must-have requirement.</Alert>}

      <div className="mt-5 grid gap-5 lg:grid-cols-2">
        <div className="panel">
          <h2 className="h2 mb-2">⚠ Watch out</h2>
          <ul className="space-y-1 text-sm">{suggestion?.watch_out.map((w) => <li key={w} className="border-b border-slate-100 py-1">{w}</li>)}</ul>
          {!suggestion?.watch_out.length && <p className="text-sm text-slate-500">Nothing to add.</p>}
        </div>
        <div className="panel space-y-3">
          <h2 className="h2">Officer final choice</h2>
          {results.map((r) => (
            <label key={r.startup_id} className={`flex cursor-pointer items-center gap-3 rounded-xl border p-3 text-sm ${picked === r.startup_id ? 'border-indigo-500 bg-indigo-50' : 'border-slate-200'}`}>
              <input type="radio" name="pick" checked={picked === r.startup_id} onChange={() => setPicked(r.startup_id)} className="accent-indigo-600" />
              <span className="flex-1 font-semibold">{r.rank}. {r.company_name}{r.rejected && <span className="ml-2 text-xs text-rose-600">failed a gate</span>}</span>
              <span className="text-slate-500">{r.score}</span>
            </label>
          ))}
          <textarea className="field h-20" placeholder="Your note (optional)" value={note} onChange={(e) => setNote(e.target.value)} maxLength={1000} />
          <button className="btn w-full" onClick={save} disabled={!!busy}>Record my choice</button>
          {choice && <p className="text-sm font-semibold text-emerald-700">✓ Recorded: {choice.company_name} at {choice.chosen_at.replace('T', ' ')}</p>}
          {error && <Alert>{error}</Alert>}
        </div>
      </div>
    </>
  )
}
