import { useState } from 'react'
import { api } from '../api.js'
import { go } from '../App.jsx'
import { Alert, DOMAINS, Heading, Tag, lakh, useAction, useApi } from '../ui.jsx'

export default function Portal({ pid }) {
  const list = useApi('/api/portal/problems')
  if (list.error) return <Alert>{list.error}</Alert>
  if (!list.data) return <span className="spinner" />
  const problem = list.data.find((p) => p.id === pid)
  if (problem) return <Apply problem={problem} />
  return (
    <>
      <Heading title="Startup portal">Problems a department has published. Pick one to send your documents.</Heading>
      <table className="table">
        <thead><tr><th>Problem</th><th>Domain</th><th>3-year budget</th><th>Deadline</th></tr></thead>
        <tbody>
          {list.data.map((p) => (
            <tr key={p.id}>
              <td><a className="link font-medium" href={`#/portal/${p.id}`}>{p.title}</a></td>
              <td>{DOMAINS[p.domain] || p.domain}</td>
              <td>{lakh(p.budget_inr_3yr)}</td>
              <td>{p.deadline || '-'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  )
}

function Apply({ problem }) {
  const apps = useApi(`/api/portal/problems/${problem.id}/applications`)
  const [name, setName] = useState('')
  const { busy, error, act } = useAction()
  const start = (e) => {
    e.preventDefault()
    act('start', async () => go(`#/apply/${(await api(`/api/portal/problems/${problem.id}/applications`, { company_name: name })).id}`))
  }
  return (
    <>
      <a className="link text-sm" href="#/portal">All published problems</a>
      <Heading title={problem.title}>{DOMAINS[problem.domain] || problem.domain}. Budget for 3 years: {lakh(problem.budget_inr_3yr)}.{problem.deadline && ` Deadline: ${problem.deadline}.`}</Heading>
      <p className="mb-6 max-w-3xl whitespace-pre-line">{problem.text}</p>

      <h2 className="section-title mb-2">Start a new application</h2>
      <form onSubmit={start} className="mb-8 flex max-w-xl gap-2">
        <label className="sr-only" htmlFor="company">Company name</label>
        <input id="company" className="field" placeholder="Registered company name" value={name} onChange={(e) => setName(e.target.value)} />
        <button className="btn shrink-0" disabled={!!busy || name.trim().length < 2}>Start application</button>
      </form>
      {error && <Alert>{error}</Alert>}

      <h2 className="section-title mb-2">Applications already started</h2>
      {apps.data?.length ? (
        <table className="table">
          <thead><tr><th>Company</th><th>Status</th></tr></thead>
          <tbody>{apps.data.map((a) => (
            <tr key={a.id}><td><a className="link" href={`#/apply/${a.id}`}>{a.company_name}</a></td>
              <td>{a.submitted ? <Tag tone="deep">Submitted</Tag> : <Tag>Draft</Tag>}</td></tr>))}</tbody>
        </table>
      ) : <p className="small">None yet.</p>}
    </>
  )
}
