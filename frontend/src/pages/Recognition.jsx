import { useUser } from '../session.js'
import { Alert, Heading, ProductImage, Tag, day, useApi, Loading } from '../ui.jsx'

export default function Recognition() {
  const list = useApi('/api/recognitions')
  if (list.error) return <Alert>{list.error}</Alert>
  if (!list.data) return <Loading />
  const rows = list.data
  const departments = new Set(rows.map((r) => r.department)).size

  return (
    <>
      <Heading title="Recognition">
        {rows.length === 1 ? '1 startup' : `${rows.length} startups`} chosen by {departments === 1 ? '1 government department' : `${departments} government departments`},
        after their documents were checked against the records. An entry appears when an officer marks a final choice. The officer&apos;s own note stays private.
      </Heading>
      {rows.length ? (
        <div className="border-b border-slate-300">{rows.map((r, i) => <Chosen key={r.problem_id} row={r} number={i + 1} />)}</div>
      ) : <p className="small">No department has made a final choice yet.</p>}
    </>
  )
}

function Chosen({ row: r, number }) {
  const user = useUser()
  return (
    <article className="grid gap-4 border-t border-slate-300 py-6 first:border-t-0 first:pt-0 md:grid-cols-[5rem_minmax(0,2fr)_minmax(0,3fr)] md:gap-8">
      <div aria-hidden="true" className="font-display text-6xl leading-none text-sun-600 md:text-7xl">{number}</div>
      <header>
        <h2 className="font-display text-xl font-semibold leading-snug text-deep-900">{r.department}</h2>
        <p className="small mt-1">Chosen on {day(r.chosen_at)}{r.category_label && ` · ${r.category_label}`}</p>
        <p className="mt-3 text-sm"><span className="small">Needed: </span>{r.need || r.problem_title}</p>
      </header>
      <div className="flex gap-4">
        <div className="h-20 w-24 shrink-0 overflow-hidden rounded-lg border border-slate-200">
          <ProductImage owner={r.product_id} photo={r.photo} name={r.product_name || r.company_name} category={r.domain} small />
        </div>
        <div className="min-w-0">
          <div className="text-lg font-bold text-deep-900">
            {r.seller_id ? <a className="link" href={`#/company/${r.seller_id}`}>{r.company_name}</a> : r.company_name}
          </div>
          {r.product_name && <div>{r.product_id ? <a className="link" href={`#/product/${r.product_id}`}>{r.product_name}</a> : r.product_name}</div>}
          <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-2 text-sm">
            {r.passed === true && <Tag tone="green">Passes every must-have</Tag>}
            {r.passed === false && <Tag tone="red">Failed a must-have check</Tag>}
            {r.claims != null && <span className="small">{r.verified_claims} of {r.claims} claims verified</span>}
            {r.sample && <Tag>Sample</Tag>}
            {user?.role === 'government' && <a className="link" href={`#/p/${r.problem_id}/results`}>See the checks</a>}
          </div>
        </div>
      </div>
    </article>
  )
}
