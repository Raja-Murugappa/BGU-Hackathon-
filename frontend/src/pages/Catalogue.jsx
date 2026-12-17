import { useState } from 'react'
import { Alert, ChosenBy, DOMAINS, Heading, ProductImage, Tag, companyStatus, rupees, useApi } from '../ui.jsx'

export default function Catalogue({ category }) {
  const list = useApi('/api/catalogue')
  const [query, setQuery] = useState('')
  if (list.error) return <Alert>{list.error}</Alert>
  if (!list.data) return <span className="spinner" />

  const all = list.data
  const words = query.toLowerCase().split(/\s+/).filter(Boolean)
  const shown = all.filter((p) => (!category || p.category === category)
    && words.every((w) => [p.name, p.summary, p.model, p.seller.company_name].join(' ').toLowerCase().includes(w)))
  const companies = new Set(all.map((p) => p.seller.id)).size

  return (
    <>
      <Heading title="Product catalogue" action={<a className="btn" href="#/startup">List your product</a>}>
        {all.length} products from {companies} companies. Each one carries the documents that back its claims, and the
        checks shown come from those documents and the government records. Companies on the debarment list are not shown.
      </Heading>

      <nav aria-label="Categories" className="mb-5 grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
        <Tile href="#/catalogue" on={!category} label="All products" count={all.length} />
        {Object.entries(DOMAINS).map(([key, label]) => (
          <Tile key={key} href={`#/catalogue/${key}`} on={category === key} label={label} count={all.filter((p) => p.category === key).length} />
        ))}
      </nav>

      <div className="mb-6 flex flex-wrap items-center gap-3">
        <label className="sr-only" htmlFor="search">Search products</label>
        <input id="search" type="search" className="field max-w-md" placeholder="Search by product, company or model"
          value={query} onChange={(e) => setQuery(e.target.value)} />
        <span className="small">{shown.length} shown</span>
      </div>

      {shown.length ? (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">{shown.map((p) => <ProductCard key={p.id} product={p} />)}</div>
      ) : (
        <p className="small">No product matches. {category && <a className="link" href="#/catalogue">Show every category</a>}</p>
      )}
    </>
  )
}

function Tile({ href, on, label, count }) {
  return (
    <a href={href} aria-current={on ? 'page' : undefined} className={`card card-link px-4 py-3 ${on ? 'border-sun-400 bg-sun-50' : ''}`}>
      <span className="block text-sm font-semibold text-deep-900">{label}</span>
      <span className="small">{count} {count === 1 ? 'product' : 'products'}</span>
    </a>
  )
}

/* One product in a grid: picture, name, company, price and what was checked. */
export function ProductCard({ product: p, showCompany = true }) {
  const [company, tone] = companyStatus(p.seller)
  return (
    <a href={`#/product/${p.id}`} className="card card-link flex flex-col overflow-hidden">
      <div className="h-36 border-b border-slate-200">
        <ProductImage owner={p.id} photo={p.photo} name={p.name} model={p.model} category={p.category} />
      </div>
      <div className="flex flex-1 flex-col p-4">
        <div className="small">{p.category_label}{p.model && ` · Model ${p.model}`}</div>
        <div className="line-clamp-2 font-semibold text-deep-900">{p.name}</div>
        {showCompany && <div className="mt-0.5 text-sm text-slate-700">{p.seller.company_name}</div>}
        <div className="mt-2 font-semibold">{p.unit_price_inr ? rupees(p.unit_price_inr) : 'Price not given'} <span className="small font-normal">{p.unit}</span></div>
        <div className="mt-3 flex flex-wrap gap-1.5">
          <Tag tone={tone}>Company: {company.toLowerCase()}</Tag>
          {p.verified_documents.length > 0 && <Tag tone="green" title={p.verified_documents.join(', ')}>Certificate verified</Tag>}
          {p.problems > 0 && <Tag tone="red">{p.problems === 1 ? '1 problem found' : `${p.problems} problems found`}</Tag>}
          {p.status !== 'listed' && <Tag>Draft: not listed</Tag>}
        </div>
        {p.recognitions.length > 0 && (
          <div className="mt-3 space-y-2">{p.recognitions.map((d) => <ChosenBy key={d} department={d} />)}</div>
        )}
      </div>
    </a>
  )
}
