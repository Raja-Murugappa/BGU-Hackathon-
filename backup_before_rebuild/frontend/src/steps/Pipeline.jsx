import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { go } from '../App.jsx'
import { AGENTS, Alert, Heading, useAction } from '../ui.jsx'

export default function Pipeline({ project, reload }) {
  const [log, setLog] = useState([])
  const [shown, setShown] = useState(0)
  const { busy, error, act } = useAction()
  const names = Object.fromEntries(project.startups.map((s) => [s.id, s.details.company_name]))

  // Show an earlier run as already finished.
  useEffect(() => {
    if (!project.has_run) return
    api(`/api/projects/${project.id}/run`).then((run) => { setLog(run.log); setShown(run.log.length) }).catch(() => {})
  }, [project.id])

  useEffect(() => {
    if (shown >= log.length) return undefined
    const timer = setTimeout(() => setShown((n) => n + 1), 260)
    return () => clearTimeout(timer)
  }, [shown, log])

  const start = () => act('run', async () => {
    setLog([])
    setShown(0)
    const run = await api(`/api/projects/${project.id}/run`, {})
    setLog(run.log)
    reload()
  })

  const done = log.slice(0, shown)
  const running = shown < log.length
  const finished = log.length > 0 && !running
  const active = running ? log[shown]?.agent : null
  const ids = project.startups.map((s) => s.id)

  return (
    <>
      <Heading step={4} title="Agents at work"
        action={<div className="flex gap-2">
          <button className="btn" onClick={start} disabled={!!busy || running || !project.approved_at || !ids.length}>
            {busy || running ? <><span className="spinner" /> Running...</> : finished ? '↻ Run again' : '▶ Run the agents'}
          </button>
          {finished && <button className="btn" onClick={() => go(`#/p/${project.id}/results`)}>See the evidence →</button>}
        </div>}>
        Every startup passes through the same line of agents. Numbers and scores are computed by plain code.
      </Heading>
      {!project.approved_at && <Alert tone="amber">Approve the <a className="link" href={`#/p/${project.id}/requirements`}>requirements</a> first.</Alert>}
      {!ids.length && <Alert tone="amber">Add at least one <a className="link" href={`#/p/${project.id}/startups`}>startup</a> first.</Alert>}
      {error && <Alert>{error}</Alert>}

      <div className="mt-3 rounded-3xl bg-slate-900 p-5 text-white">
        <div className="flex gap-1 overflow-x-auto p-2">
          {AGENTS.map((a, i) => {
            const mine = done.filter((s) => s.agent === a.name)
            const complete = ids.length > 0 && mine.length >= ids.length
            const problems = mine.reduce((sum, s) => sum + s.problems, 0)
            return (
              <div key={a.name} className="flex min-w-[130px] flex-1 items-center">
                <div className={`h-full flex-1 rounded-2xl p-3 text-center ring-2 transition ${
                  active === a.name ? 'scale-105 bg-indigo-600 ring-indigo-300 shadow-lg shadow-indigo-500/40'
                    : complete ? 'bg-slate-800 ring-emerald-500' : 'bg-slate-800 ring-slate-700'}`}>
                  <div className={`text-3xl ${active === a.name ? 'animate-bounce' : ''}`}>{a.icon}</div>
                  <div className="mt-1 text-xs font-bold">{a.name}</div>
                  <div className="text-[11px] text-slate-400">{a.does}</div>
                  <div className="mt-1 h-4 text-[11px] font-semibold">
                    {complete && (problems ? <span className="text-amber-300">{problems} issue(s)</span> : <span className="text-emerald-300">✓ done</span>)}
                  </div>
                </div>
                {i < AGENTS.length - 1 && <span className={`px-0.5 ${complete ? 'text-emerald-400' : 'text-slate-600'}`}>➜</span>}
              </div>
            )
          })}
        </div>
        <div className="mt-3 h-1.5 rounded bg-slate-700"><div className="h-full rounded bg-emerald-400 transition-all" style={{ width: `${log.length ? (shown / log.length) * 100 : 0}%` }} /></div>
      </div>

      {done.length > 0 && (
        <div className="panel mt-4">
          <h2 className="h2 mb-2">Live feed</h2>
          <ul className="max-h-80 space-y-1 overflow-y-auto">
            {[...done].reverse().map((s, i) => (
              <li key={done.length - i} className="rise flex gap-3 border-b border-slate-100 py-1 text-sm">
                <span className="w-44 shrink-0 truncate font-semibold">{names[s.startup_id] || s.startup_id}</span>
                <span className="w-40 shrink-0 text-slate-500">{s.agent}</span>
                <span className={s.problems ? 'text-rose-700' : 'text-slate-600'}>{s.problems ? '⚑ ' : '✓ '}{s.message}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </>
  )
}
