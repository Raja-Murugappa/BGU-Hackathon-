import Problem from '../steps/Problem.jsx'
import Requirements from '../steps/Requirements.jsx'
import Submissions from '../steps/Submissions.jsx'
import Suppliers from '../steps/Suppliers.jsx'
import Checks from '../steps/Checks.jsx'
import Results from '../steps/Results.jsx'
import Decision from '../steps/Decision.jsx'
import { Alert, DOMAINS, Tag, useApi } from '../ui.jsx'

const STEPS = [
  ['problem', 'Problem', Problem], ['requirements', 'Requirements and documents', Requirements],
  ['submissions', 'Applications', Submissions], ['suppliers', 'Suggested suppliers', Suppliers],
  ['checks', 'Run checks', Checks],
  ['results', 'Evidence', Results], ['decision', 'Decision', Decision],
]

export default function Project({ pid, step, sid }) {
  const project = useApi(`/api/problems/${pid}`)
  if (project.error) return <Alert>{project.error}</Alert>
  if (!project.data) return <p className="small"><span className="spinner" /> Loading...</p>
  const p = project.data
  const current = STEPS.find(([key]) => key === step) || STEPS[1]
  const Step = current[2]
  const submitted = p.startups.filter((s) => s.submitted).length

  return (
    <>
      <div className="mb-4">
        <a className="link text-sm" href="#/government">All problems</a>
        <div className="mt-1 flex flex-wrap items-baseline gap-x-3">
          <span className="heading text-2xl font-medium tracking-[-0.03em] text-deep-900">{p.title}</span>
          <span className="small">{p.department} · {DOMAINS[p.domain]} · budget Rs {(p.budget_inr_3yr / 100000).toFixed(2)} lakh for 3 years</span>
          <Tag tone={p.status === 'published' ? 'green' : 'grey'}>{p.status === 'published' ? 'Published' : 'Draft'}</Tag>
        </div>
      </div>
      <nav className="mb-6 flex flex-wrap border-b border-slate-300 text-sm">
        {STEPS.map(([key, label], i) => (
          <a key={key} href={`#/p/${pid}/${key}`}
            className={`tab ${current[0] === key ? 'tab-on' : 'tab-off'}`}>
            <span className="font-display mr-1.5 text-xl text-sun-600">{i + 1}</span>{label}{key === 'submissions' ? ` (${submitted})` : ''}
          </a>
        ))}
      </nav>
      <div key={current[0]} className="page-in in-project">
        <Step project={p} update={project.set} reload={project.reload} sid={sid} />
      </div>
    </>
  )
}
