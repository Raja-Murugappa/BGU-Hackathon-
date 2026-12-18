import { useState } from 'react'
import { api } from '../api.js'
import { go } from '../App.jsx'
import { useUser } from '../session.js'
import { Alert, DOMAINS, Heading, Tag, lakh, useAction, useApi, Loading } from '../ui.jsx'

export default function Portal({ pid }) {
  const list = useApi('/api/portal/problems')
  if (list.error) return <Alert>{list.error}</Alert>
  if (!list.data) return <Loading />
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
  const user = useUser()
  const apps = useApi(`/api/portal/problems/${problem.id}/applications`)
  const company = useApi(`/api/sellers/${user.seller_id}`)
  const [picked, setPicked] = useState(null)
  const { busy, error, act } = useAction()
  const listed = (company.data?.products || []).filter((p) => p.status === 'listed')
  const product = picked ?? listed[0]?.id ?? ''                 // the first listed product, until another is chosen
  const start = (e) => {
    e.preventDefault()
    act('start', async () => go(`#/apply/${(await api(`/api/portal/problems/${problem.id}/applications`, product ? { product_id: product } : {})).id}`))
  }
  return (
    <>
      <a className="link text-sm" href="#/portal">All published problems</a>
      <Heading title={problem.title}>{DOMAINS[problem.domain] || problem.domain}. Budget for 3 years: {lakh(problem.budget_inr_3yr)}.{problem.deadline && ` Deadline: ${problem.deadline}.`}</Heading>
      <p className="mb-6 max-w-[68ch] whitespace-pre-line">{problem.text}</p>

      <h2 className="section-title mb-2">Start a new application as {user.name}</h2>
      <form onSubmit={start} className="mb-8 flex max-w-2xl flex-wrap items-end gap-2">
        <div className="min-w-[16rem] flex-1">
          <label className="label" htmlFor="product">Apply with</label>
          <select id="product" className="field" value={product} disabled={!company.data} onChange={(e) => setPicked(e.target.value)}>
            {listed.map((p) => <option key={p.id} value={p.id}>{p.name} ({p.category_label})</option>)}
            <option value="">No product: start with an empty form</option>
          </select>
        </div>
        <button className="btn shrink-0" disabled={!!busy || !company.data}>Start application</button>
      </form>
      {company.data && !listed.length && (
        <p className="small -mt-5 mb-8 max-w-2xl">
          You have no product in the catalogue yet. <a className="link" href="#/startup">List one</a> and its documents, details and price fill in the application for you.
        </p>
      )}
      {error && <Alert>{error}</Alert>}

      <h2 className="section-title mb-2">Your applications for this problem</h2>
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
