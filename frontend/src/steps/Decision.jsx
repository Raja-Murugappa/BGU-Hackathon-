import { useState } from 'react'
import { api } from '../api.js'
import { Alert, Heading, NoRun, Tag, count, useAction, useApi } from '../ui.jsx'

export default function Decision({ project, reload }) {
  const run = useApi(`/api/problems/${project.id}/run`)
  if (!run.data) return <NoRun run={run} pid={project.id} />
  return <Choose project={project} run={run.data} saved={() => { run.reload(); reload() }} />
}

function Choose({ project, run: { suggestion, results, choice }, saved }) {
  const [picked, setPicked] = useState(choice?.startup_id || suggestion?.startup_id || results[0]?.startup_id)
  const [note, setNote] = useState(choice?.note || '')
  const { busy, error, act } = useAction()
  const save = () => act('save', async () => { await api(`/api/problems/${project.id}/choice`, { startup_id: picked, note }); saved() })
  const chosen = results.find((r) => r.startup_id === picked)

  return (
    <>
      <Heading title="Decision">The checks suggest. The officer decides, and the choice is recorded with a note.</Heading>
      {suggestion ? (
        <div className="card mb-6 border-l-4 border-l-sun-400 bg-sun-50 px-5 py-4">
          <div className="text-sm font-semibold text-deep-900">Suggested: {suggestion.company_name}</div>
          <p className="mt-1 whitespace-pre-line text-sm">{suggestion.reason}</p>
        </div>
      ) : <Alert tone="amber">No startup passes every must-have requirement.</Alert>}

      {suggestion?.watch_out.length > 0 && (
        <>
          <h2 className="section-title mb-2">Points to note</h2>
          <ul className="mb-6 list-disc pl-5 text-sm">{suggestion.watch_out.map((w) => <li key={w}>{w}</li>)}</ul>
        </>
      )}

      <h2 className="section-title mb-2">Final choice</h2>
      <table className="table mb-3">
        <thead><tr><th className="w-10" /><th>Startup</th><th>Result</th><th className="text-right">Score</th></tr></thead>
        <tbody>
          {results.map((r) => (
            <tr key={r.startup_id} className="cursor-pointer" onClick={() => setPicked(r.startup_id)}>
              <td><input type="radio" name="pick" aria-label={r.company_name} checked={picked === r.startup_id} onChange={() => setPicked(r.startup_id)} /></td>
              <td>{r.company_name}</td>
              <td>{r.rejected ? <Tag tone="red">Rejected</Tag> : <Tag tone="green">Passes all must-haves</Tag>}{r.manual_checks.length > 0 && <> <Tag tone="amber">{count(r.manual_checks.length, 'manual check')}</Tag></>}</td>
              <td className="text-right">{r.score}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {chosen?.rejected && <Alert tone="amber">This startup failed a must-have requirement. Give the reason in the note.</Alert>}
      <label className="label" htmlFor="note">Note for the record</label>
      <textarea id="note" className="field mb-3 h-24 max-w-2xl" maxLength={1000} value={note} onChange={(e) => setNote(e.target.value)} />
      <div><button className="btn" onClick={save} disabled={!!busy || !picked}>Mark as final choice</button></div>
      {error && <div className="mt-3"><Alert>{error}</Alert></div>}
      {choice && <p className="mt-3 text-sm text-green-800">Recorded: {choice.company_name}, {choice.chosen_at.replace('T', ' ')}.</p>}
    </>
  )
}
