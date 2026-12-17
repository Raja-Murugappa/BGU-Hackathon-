import { useState } from 'react'
import { api } from '../api.js'
import { go } from '../App.jsx'
import { Alert, DOMAINS, Heading, Tag, lakh, useAction, useApi } from '../ui.jsx'

export default function Portal({ pid, cid }) {
  const list = useApi('/api/portal/problems')
  if (list.error) return <Alert>{list.error}</Alert>
  if (!list.data) return <span className="spinner" />
  const problem = list.data.find((p) => p.id === pid)
  if (problem) return <Apply problem={problem} cid={cid} />
  return (
    <>
      <Heading title="Published problems">Problems a department has published. Pick one to apply with a product from the catalogue.</Heading>
      <table className="table">
        <thead><tr><th>Problem</th><th>Department</th><th>Domain</th><th>3-year budget</th><th>Deadline</th></tr></thead>
        <tbody>
          {list.data.map((p) => (
            <tr key={p.id}>
              <td><a className="link font-medium" href={`#/portal/${p.id}`}>{p.title}</a></td>
              <td>{p.department}</td>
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

function Apply({ problem, cid }) {
  const apps = useApi(`/api/portal/problems/${problem.id}/applications`)
  const companies = useApi('/api/sellers')
  const [seller, setSeller] = useState(cid || '')
  const company = useApi(seller ? `/api/sellers/${seller}` : null)
  const [product, setProduct] = useState('')
  const [name, setName] = useState('')
  const { busy, error, act } = useAction()

  const listed = company.data?.products.filter((p) => p.status === 'listed') || []
  const chosen = product || (listed.length === 1 ? listed[0].id : '')
  const open = (body) => act('start', async () => go(`#/apply/${(await api(`/api/portal/problems/${problem.id}/applications`, body)).id}`))

  return (
    <>
      <a className="link text-sm" href={cid ? `#/startup/${cid}` : '#/portal'}>{cid ? 'Back to the company dashboard' : 'All published problems'}</a>
      <Heading title={problem.title}>
        {problem.department}. {DOMAINS[problem.domain] || problem.domain}. Budget for 3 years: {lakh(problem.budget_inr_3yr)}.{problem.deadline && ` Deadline: ${problem.deadline}.`}
      </Heading>
      <p className="mb-8 max-w-3xl whitespace-pre-line">{problem.text}</p>

      <h2 className="section-title">Apply with a catalogue product</h2>
      <p className="small mb-3 max-w-3xl">Your company details, the product&apos;s documents, the details typed from them and its price are filled in for you. You can change anything before you submit.</p>
      <form onSubmit={(e) => { e.preventDefault(); open({ seller_id: seller, product_id: chosen }) }} className="card mb-4 grid max-w-3xl gap-4 p-5 sm:grid-cols-2">
        <div>
          <label className="label" htmlFor="seller">Your company</label>
          <select id="seller" className="field" value={seller} onChange={(e) => { setSeller(e.target.value); setProduct('') }}>
            <option value="">Choose a company</option>
            {companies.data?.map((c) => <option key={c.id} value={c.id}>{c.company_name}{c.sample ? ' (sample)' : ''}</option>)}
          </select>
        </div>
        <div>
          <label className="label" htmlFor="product">Product</label>
          <select id="product" className="field" value={chosen} disabled={!listed.length} onChange={(e) => setProduct(e.target.value)}>
            <option value="">{!seller ? 'Choose a company first' : !company.data ? 'Loading...' : listed.length ? 'Choose a product' : 'No product in the catalogue yet'}</option>
            {listed.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
        </div>
        <div className="flex flex-wrap items-center gap-3 sm:col-span-2">
          <button className="btn" disabled={!!busy || !seller || !chosen}>Start application</button>
          {seller && company.data && !listed.length
            ? <span className="small">This company has no listed product. <a className="link" href={`#/startup/${seller}/product/new`}>Add one</a>.</span>
            : <span className="small">New here? <a className="link" href="#/startup">Register your company</a> first.</span>}
        </div>
      </form>

      <details className="mb-8 max-w-3xl text-sm">
        <summary className="cursor-pointer text-deep-700">Apply without a catalogue product</summary>
        <p className="small mt-2">You type the company details and upload every document yourself.</p>
        <form onSubmit={(e) => { e.preventDefault(); open({ company_name: name }) }} className="mt-2 flex max-w-xl gap-2">
          <label className="sr-only" htmlFor="company">Company name</label>
          <input id="company" className="field" placeholder="Registered company name" value={name} onChange={(e) => setName(e.target.value)} />
          <button className="btn-plain shrink-0" disabled={!!busy || name.trim().length < 2}>Start application</button>
        </form>
      </details>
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
