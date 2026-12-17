import { Alert, Heading, ProductImage, Tag, day, useApi } from '../ui.jsx'

export default function Recognition() {
  const list = useApi('/api/recognitions')
  if (list.error) return <Alert>{list.error}</Alert>
  if (!list.data) return <span className="spinner" />
  const rows = list.data
  const departments = new Set(rows.map((r) => r.department)).size

  return (
    <>
      <Heading title="Recognition">
        {rows.length === 1 ? '1 startup' : `${rows.length} startups`} chosen by {departments === 1 ? '1 government department' : `${departments} government departments`},
        after their documents were checked against the records. An entry appears when an officer marks a final choice. The officer&apos;s own note stays private.
      </Heading>
      {rows.length ? (
        <div className="grid gap-6 md:grid-cols-2">{rows.map((r) => <Chosen key={r.problem_id} row={r} />)}</div>
      ) : <p className="small">No department has made a final choice yet.</p>}
    </>
  )
}

function Chosen({ row: r }) {
  return (
    <article className="card flex flex-col overflow-hidden">
      <header className="border-b-4 border-sun-400 bg-deep-800 px-5 py-4 text-white">
        <div className="text-xs font-semibold uppercase tracking-wider text-sun-200">Selected by</div>
        <h2 className="text-lg font-semibold leading-snug">{r.department}</h2>
      </header>
      <div className="flex flex-1 gap-4 p-5">
        <div className="h-20 w-24 shrink-0 overflow-hidden rounded-lg border border-slate-200">
          <ProductImage owner={r.product_id} photo={r.photo} name={r.product_name || r.company_name} category={r.domain} small />
        </div>
        <div className="min-w-0">
          <div className="text-lg font-semibold text-deep-900">
            {r.seller_id ? <a className="link" href={`#/company/${r.seller_id}`}>{r.company_name}</a> : r.company_name}
          </div>
          {r.product_name && <div className="text-sm">{r.product_id ? <a className="link" href={`#/product/${r.product_id}`}>{r.product_name}</a> : r.product_name}</div>}
          <p className="mt-3 text-sm"><span className="small">What the department needed: </span>{r.need || r.problem_title}</p>
        </div>
      </div>
      <footer className="flex flex-wrap items-center gap-x-3 gap-y-2 border-t border-slate-200 bg-deep-50/50 px-5 py-3 text-sm">
        <span className="font-medium">Chosen on {day(r.chosen_at)}</span>
        {r.category_label && <Tag tone="deep">{r.category_label}</Tag>}
        {r.passed === true && <Tag tone="green">Passes every must-have</Tag>}
        {r.passed === false && <Tag tone="red">Failed a must-have check</Tag>}
        {r.claims != null && <span className="small">{r.verified_claims} of {r.claims} claims verified</span>}
        {r.sample && <Tag>Sample</Tag>}
        <a className="link ml-auto" href={`#/p/${r.problem_id}/results`}>See the checks</a>
      </footer>
    </article>
  )
}
