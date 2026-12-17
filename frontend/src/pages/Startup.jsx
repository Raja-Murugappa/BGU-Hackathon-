import { useEffect, useState } from 'react'
import { api, fileUrl } from '../api.js'
import { go } from '../App.jsx'
import { Alert, ChosenBy, CompanyBadges, DOMAINS, DocumentSlot, Heading, Tag, companyStatus, day, useAction, useApi } from '../ui.jsx'

export default function Startup({ cid }) {
  return cid ? <Dashboard cid={cid} /> : <Choose />
}

function Choose() {
  const list = useApi('/api/sellers')
  const [name, setName] = useState('')
  const [about, setAbout] = useState('')
  const { busy, error, act } = useAction()
  const register = (e) => {
    e.preventDefault()
    act('register', async () => go(`#/startup/${(await api('/api/sellers', { company_name: name, about })).id}`))
  }
  return (
    <>
      <Heading title="For startups">
        Register your company once. List each product with the documents that prove what it does. When a department
        publishes a problem, apply with one of your products: its documents, details and price are filled in for you.
      </Heading>
      <div className="grid items-start gap-8 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
        <section className="card p-5">
          <h2 className="section-title">Register a new company</h2>
          <p className="small mb-4">You add the registration numbers and the certificate on the next page.</p>
          <form onSubmit={register} className="space-y-3">
            <div>
              <label className="label" htmlFor="name">Registered company name</label>
              <input id="name" className="field" maxLength={120} value={name} onChange={(e) => setName(e.target.value)} />
            </div>
            <div>
              <label className="label" htmlFor="about">What the company does (optional)</label>
              <textarea id="about" className="field h-24" maxLength={2000} value={about} onChange={(e) => setAbout(e.target.value)} />
            </div>
            <button className="btn" disabled={!!busy || name.trim().length < 2}>Register company</button>
          </form>
          {error && <div className="mt-3"><Alert>{error}</Alert></div>}
        </section>

        <section>
          <h2 className="section-title">Already registered? Choose your company</h2>
          <p className="small mb-3">This prototype has no login, so any company can be opened.</p>
          {list.error && <Alert>{list.error}</Alert>}
          {list.data && (
            <table className="table">
              <thead><tr><th>Company</th><th className="w-24">Products</th><th>Records</th></tr></thead>
              <tbody>
                {list.data.map((c) => {
                  const [status, tone] = companyStatus(c)
                  return (
                    <tr key={c.id}>
                      <td><a className="link font-medium" href={`#/startup/${c.id}`}>{c.company_name}</a>{c.sample && <span className="small"> · sample</span>}</td>
                      <td>{c.products}</td>
                      <td><Tag tone={tone}>{status}</Tag></td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          )}
        </section>
      </div>
    </>
  )
}

function Dashboard({ cid }) {
  const company = useApi(`/api/sellers/${cid}`)
  const open = useApi('/api/portal/problems')
  if (company.error) return <Alert>{company.error}</Alert>
  if (!company.data) return <span className="spinner" />
  const c = company.data
  const listed = c.products.filter((p) => p.status === 'listed')

  return (
    <>
      <a className="link text-sm" href="#/startup">All companies</a>
      <Heading title={c.company_name} action={<a className="btn-plain" href={`#/company/${c.id}`}>See the public page</a>}>
        Your company profile, products and applications. {c.missing.length ? `The profile still needs: ${c.missing.join('; ')}.` : 'The profile is complete.'}
      </Heading>

      <Profile company={c} replace={company.set} />

      <section className="mb-10">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <h2 className="section-title">Products ({c.products.length})</h2>
          <a className="btn" href={`#/startup/${c.id}/product/new`}>Add a product</a>
        </div>
        {c.products.length ? (
          <table className="table">
            <thead><tr><th>Product</th><th>Category</th><th>Status</th><th>Still missing</th><th>Checks</th></tr></thead>
            <tbody>
              {c.products.map((p) => (
                <tr key={p.id}>
                  <td><a className="link font-medium" href={`#/startup/${c.id}/product/${p.id}`}>{p.name}</a></td>
                  <td>{p.category_label}</td>
                  <td>{p.status === 'listed' ? <Tag tone="deep">Listed</Tag> : <Tag>Draft</Tag>}</td>
                  <td>{p.missing ? `${p.missing} ${p.missing === 1 ? 'item' : 'items'}` : 'Nothing'}{p.missing > 0 && p.sample && p.status === 'listed' && <span className="small"> (sample, listed as imported)</span>}</td>
                  <td>
                    {p.problems > 0 ? <Tag tone="red">{p.problems === 1 ? '1 problem found' : `${p.problems} problems found`}</Tag>
                      : p.verified_documents.length > 0 ? <Tag tone="green">Certificate verified</Tag> : <span className="text-slate-500">-</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : <p className="small">No products yet. When you add one, the page lists the documents that buyers in its category ask for.</p>}
      </section>

      <section className="mb-10">
        <h2 className="section-title">Problems you can apply to</h2>
        <p className="small mb-3">
          Published by departments. Applying with a listed product fills in your company details, the product&apos;s documents and its price.
          {!listed.length && ' List a product in the catalogue first.'}
        </p>
        {open.data?.length ? (
          <table className="table">
            <thead><tr><th>Problem</th><th>Department</th><th>Domain</th><th>Deadline</th><th className="w-24" /></tr></thead>
            <tbody>
              {open.data.map((p) => (
                <tr key={p.id}>
                  <td className="font-medium">{p.title}</td>
                  <td>{p.department}</td>
                  <td>{DOMAINS[p.domain] || p.domain}</td>
                  <td className="whitespace-nowrap">{p.deadline || '-'}</td>
                  <td><a className="link" href={`#/portal/${p.id}/${c.id}`}>Apply</a></td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : <p className="small">{open.data ? 'No problem is published right now.' : <span className="spinner" />}</p>}
      </section>

      <section className="mb-10">
        <h2 className="section-title mb-3">Your applications ({c.applications.length})</h2>
        {c.applications.length ? (
          <table className="table">
            <thead><tr><th>Problem</th><th>Product</th><th>Status</th><th>Started</th></tr></thead>
            <tbody>
              {c.applications.map((a) => (
                <tr key={a.id}>
                  <td><a className="link font-medium" href={`#/apply/${a.id}`}>{a.problem_title}</a></td>
                  <td>{a.product_name || '-'}</td>
                  <td>{a.submitted ? <Tag tone="deep">Submitted</Tag> : <Tag>Draft</Tag>}</td>
                  <td className="whitespace-nowrap">{day(a.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : <p className="small">None yet.</p>}
      </section>

      {c.recognitions.length > 0 && (
        <section className="mb-10">
          <h2 className="section-title mb-3">Chosen by a government department</h2>
          <div className="max-w-3xl space-y-2">
            {c.recognitions.map((r) => (
              <ChosenBy key={r.problem_id} department={r.department} date={r.chosen_at}
                problem={r.product_name ? `${r.product_name}, for ${r.problem_title}` : r.problem_title} />
            ))}
          </div>
        </section>
      )}
    </>
  )
}

const pick = (c) => ({ company_name: c.company_name, about: c.about || '', details: c.details })

function Profile({ company: c, replace }) {
  const [form, setForm] = useState(() => pick(c))
  const [dirty, setDirty] = useState(false)
  const { busy, error, act } = useAction()
  useEffect(() => { setForm(pick(c)); setDirty(false) }, [c])

  const change = (next) => { setForm(next); setDirty(true) }
  const saved = async () => { if (dirty) replace(await api(`/api/sellers/${c.id}`, form, 'PUT')) }
  const upload = (file) => act('certificate', async () => {
    await saved()
    const body = new FormData()
    body.append('file', file)
    replace(await api(`/api/sellers/${c.id}/certificate`, body))
  })
  const certificate = {
    key: 'company_certificate', title: 'Company registration certificate', required: !c.sample, fields: [], notes: [],
    question: 'Upload the certificate of incorporation.', file: c.certificate, status: c.certificate ? 'Uploaded' : 'Not uploaded',
    why_needed: 'You upload it once. It is copied into every application you make.',
  }

  return (
    <section className="mb-10">
      <h2 className="section-title mb-3">Company profile</h2>
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <div className="card p-5">
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label className="label" htmlFor="company_name">Registered company name</label>
              <input id="company_name" className="field" maxLength={120} value={form.company_name} onChange={(e) => change({ ...form, company_name: e.target.value })} />
            </div>
            {c.fields.map((f) => (
              <div key={f.key}>
                <label className="label" htmlFor={f.key}>{f.label}{f.required ? ' (required)' : ''}</label>
                <input id={f.key} className="field" maxLength={60} value={form.details[f.key] || ''}
                  onChange={(e) => change({ ...form, details: { ...form.details, [f.key]: e.target.value } })} />
              </div>
            ))}
            <div className="sm:col-span-2">
              <label className="label" htmlFor="about">What the company does</label>
              <textarea id="about" className="field h-20" maxLength={2000} value={form.about} onChange={(e) => change({ ...form, about: e.target.value })} />
            </div>
          </div>
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <button className="btn-plain" onClick={() => act('save', saved)} disabled={!!busy || !dirty || form.company_name.trim().length < 2}>
              {busy === 'save' ? <><span className="spinner" /> Saving</> : 'Save profile'}
            </button>
            {dirty && <span className="small">Unsaved changes. They are also saved when you upload the certificate.</span>}
          </div>
          {error && <div className="mt-3"><Alert>{error}</Alert></div>}
        </div>
        <div className="card p-5">
          <h3 className="mb-3 font-semibold text-deep-900">What the government records say</h3>
          <CompanyBadges badges={c.badges} reasons />
          <p className="small mt-4">Checked against the sample records each time you save. &quot;Not in our records&quot; means a person checks it by hand. It is not a fail.</p>
        </div>
      </div>
      <div className="mt-4">
        <DocumentSlot slot={certificate} href={c.certificate ? fileUrl(c.id, c.certificate) : ''} busy={busy === 'certificate'} onFile={upload} />
      </div>
    </section>
  )
}
