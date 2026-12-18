import { useState } from 'react'
import { fileUrl } from '../api.js'
import { Alert, ChosenBy, CompanyBadges, ProductImage, STATUS, Tag, companyStatus, rupees, stockPhoto, useApi, Loading } from '../ui.jsx'

export default function Product({ pid }) {
  const product = useApi(`/api/products/${pid}`)
  const [shown, setShown] = useState(0)
  if (product.error) return <Alert>{product.error}</Alert>
  if (!product.data) return <Loading />
  const p = product.data
  const photo = p.photos[Math.min(shown, p.photos.length - 1)] || ''
  const [company, tone] = companyStatus(p.seller)
  const stock = !photo && stockPhoto(p.id)

  return (
    <>
      <a className="link text-sm" href={`#/catalogue/${p.category}`}>{p.category_label} products</a>
      {p.status !== 'listed' && <Alert tone="amber">This product is a draft. It is not shown in the catalogue yet.</Alert>}
      {p.seller.debarred && <Alert>The company is on the debarment list, so this product is not shown in the catalogue.</Alert>}
      {p.warnings.length > 0 && (
        <div className="mt-4"><Alert>
          <b>Text in this listing tries to instruct the evaluator.</b> It is treated as data and was not followed.
          <ul className="mt-1 list-disc pl-5">{p.warnings.map((w) => <li key={w}>{w}</li>)}</ul>
        </Alert></div>
      )}

      <div className="mb-10 mt-4 grid gap-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        <div>
          <div className="card aspect-[4/3] overflow-hidden"><ProductImage owner={p.id} photo={photo} name={p.name} model={p.model} category={p.category} /></div>
          {stock && (
            <p className="small mt-2">
              Representative photo, not this company&apos;s own product. {stock.shows}.{' '}
              {stock.page
                ? <a className="link" href={stock.page} target="_blank" rel="noreferrer">Photo: {stock.author}, {stock.license}</a>
                : <>Photo: {stock.author}, {stock.license}</>}
            </p>
          )}
          {p.photos.length > 1 && (
            <div className="mt-3 flex gap-2">
              {p.photos.map((f, i) => (
                <button key={f} type="button" onClick={() => setShown(i)} aria-label={`Show photo ${i + 1}`}
                  className={`h-16 w-20 overflow-hidden rounded-lg border-2 ${i === shown ? 'border-sun-400' : 'border-slate-200'}`}>
                  <img src={fileUrl(p.id, f)} alt="" className="h-full w-full object-cover" />
                </button>
              ))}
            </div>
          )}
        </div>

        <div>
          <div className="small">{p.category_label}{p.model && ` · Model ${p.model}`}{p.sample && ' · Sample product'}</div>
          <h1 className="page-title mt-1">{p.name}</h1>
          <p className="mt-3 max-w-[60ch]">{p.summary}</p>

          <dl className="ruled mt-5 grid grid-cols-2 gap-x-6 gap-y-4 sm:grid-cols-3">
            <Fact label="Price" strong>{p.unit_price_inr ? `${rupees(p.unit_price_inr)} ${p.unit}` : 'Not given'}</Fact>
            <Fact label="Yearly running cost">{p.running_cost_per_year_inr ? rupees(p.running_cost_per_year_inr) : 'None given'}</Fact>
            <Fact label="Compared with reference item">{p.price_item || 'Not given'}</Fact>
            <Fact label="Warranty">{p.warranty_months ? `${p.warranty_months} months` : 'Not given'}</Fact>
            <Fact label="Delivery time">{p.lead_time_days ? `${p.lead_time_days} days` : 'Not given'}</Fact>
            <Fact label="Delivers to">{p.delivery_area || 'Not given'}</Fact>
          </dl>

          <div className="ruled mt-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div className="small">Sold by</div>
                <a className="link text-lg font-semibold" href={`#/company/${p.seller.id}`}>{p.seller.company_name}</a>
                {p.seller.state && <div className="small">Registered in {p.seller.state}</div>}
              </div>
              <Tag tone={tone}>{company}</Tag>
            </div>
            <div className="mt-3"><CompanyBadges badges={p.seller.badges} /></div>
          </div>

          {p.recognitions.length > 0 && (
            <div className="mt-4 space-y-2">
              {p.recognitions.map((r) => <ChosenBy key={r.problem_id} department={r.department} problem={r.problem_title} date={r.chosen_at} />)}
            </div>
          )}
        </div>
      </div>

      <section className="mb-10">
        <h2 className="section-title mb-1">Specifications</h2>
        <p className="small mb-3">Each value the company typed is looked for in the document it came from. Battery figures are tested by the battery maths when the product is offered for a problem.</p>
        {p.facts.length ? (
          <table className="table">
            <thead><tr><th>Detail</th><th>Value</th><th>Checked against the document</th></tr></thead>
            <tbody>
              {p.facts.map((f, i) => (
                <tr key={i}>
                  <td>{f.label}</td>
                  <td className="font-medium">{f.value}</td>
                  <td><Tag tone={f.tone}>{f.state}</Tag></td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : <p className="small">No details typed yet.</p>}
      </section>

      <section className="mb-10">
        <h2 className="section-title mb-3">Documents</h2>
        <table className="table">
          <thead><tr><th>Document</th><th>Status</th><th>File</th><th>Notes</th></tr></thead>
          <tbody>
            {p.slots.map((s) => (
              <tr key={s.key}>
                <td>{s.title} <span className="small">({s.required ? 'required' : 'optional'})</span></td>
                <td className="whitespace-nowrap"><Tag tone={STATUS[s.status]}>{s.status}</Tag></td>
                <td>{s.file ? <a className="link" href={fileUrl(p.id, s.file)} target="_blank" rel="noreferrer">{s.file}</a> : <span className="text-slate-500">none</span>}</td>
                <td className="text-sm">{s.notes.join(' ') || <span className="text-slate-500">-</span>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </>
  )
}

function Fact({ label, strong, children }) {
  return (
    <div>
      <dt className="small">{label}</dt>
      <dd className={strong ? 'text-lg font-semibold text-deep-900' : 'font-medium'}>{children}</dd>
    </div>
  )
}
