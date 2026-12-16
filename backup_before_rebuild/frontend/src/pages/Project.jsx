import Problem from '../steps/Problem.jsx'
import Requirements from '../steps/Requirements.jsx'
import Startups from '../steps/Startups.jsx'
import Pipeline from '../steps/Pipeline.jsx'
import Results from '../steps/Results.jsx'
import Decision from '../steps/Decision.jsx'
import { Alert, useApi } from '../ui.jsx'

const STEPS = [
  ['problem', 'Problem', Problem], ['requirements', 'Requirements', Requirements], ['startups', 'Startups', Startups],
  ['agents', 'Agents', Pipeline], ['results', 'Evidence', Results], ['decision', 'Decision', Decision],
]

export default function Project({ pid, step, sid }) {
  const project = useApi(`/api/projects/${pid}`)
  if (project.error) return <main className="mx-auto max-w-7xl p-5"><Alert>{project.error}</Alert></main>
  if (!project.data) return <main className="mx-auto max-w-7xl p-10 text-slate-500"><span className="spinner" /> Loading...</main>
  const p = project.data
  const done = {
    problem: true, requirements: !!p.approved_at, startups: p.startups.length > 0,
    agents: p.has_run, results: p.has_run, decision: !!p.choice,
  }
  const current = STEPS.find(([key]) => key === step) || STEPS[1]
  const Step = current[2]

  return (
    <>
      <div className="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto max-w-7xl px-5 pt-3">
          <div className="truncate text-sm font-bold">{p.title} <span className="font-normal text-slate-500">· {p.department}</span></div>
          <ol className="flex overflow-x-auto py-2">
            {STEPS.map(([key, label], i) => (
              <li key={key} className="flex min-w-max flex-1 items-center">
                <a href={`#/p/${pid}/${key}`} className="flex items-center gap-2 text-sm font-semibold">
                  <span className={`grid h-7 w-7 place-items-center rounded-full text-xs ${
                    current[0] === key ? 'bg-indigo-600 text-white ring-4 ring-indigo-100'
                      : done[key] ? 'bg-emerald-500 text-white' : 'bg-slate-200 text-slate-600'}`}>
                    {done[key] && current[0] !== key ? '✓' : i + 1}
                  </span>
                  <span className={current[0] === key ? 'text-indigo-700' : 'text-slate-600'}>{label}</span>
                </a>
                {i < STEPS.length - 1 && <span className={`mx-3 h-0.5 flex-1 rounded ${done[key] ? 'bg-emerald-400' : 'bg-slate-200'}`} />}
              </li>
            ))}
          </ol>
        </div>
      </div>
      <main className="mx-auto max-w-7xl px-5 py-6">
        <Step key={current[0]} project={p} update={project.set} reload={project.reload} sid={sid} />
      </main>
    </>
  )
}
