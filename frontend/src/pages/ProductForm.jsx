import { useEffect, useState } from 'react'
import { api, fileUrl } from '../api.js'
import { go } from '../App.jsx'
import { Alert, DOMAINS, DocumentSlot, Heading, Tag, useAction, useApi } from '../ui.jsx'

export default function ProductForm({ cid, pid }) {
  return pid === 'new' ? <NewProduct cid={cid} /> : <EditProduct cid={cid} pid={pid} />
}

function NewProduct({ cid }) {
  const [name, setName] = useState('')
  const [category, setCategory] = useState('')
  const { busy, error, act } = useAction()
  const create = (e) => {
    e.preventDefault()
    act('create', async () => go(`#/startup/${cid}/product/${(await api(`/api/sellers/${cid}/products`, { name, category })).id}`))
  }
  return (
    <>
      <a className="link text-sm" href={`#/startup/${cid}`}>Back to the company dashboard</a>
      <Heading title="Add a product">
        Start with a name and a category. The category decides which documents buyers ask for. The next page lists them.
      </Heading>
      <form onSubmit={create} className="card max-w-2xl space-y-5 p-5">
        <div>
          <label className="label" htmlFor="name">Product name</label>
          <input id="name" className="field" maxLength={120} placeholder="For example: BT-140X GPS tracker with panic button"
            value={name} onChange={(e) => setName(e.target.value)} />
        </div>
        <fieldset>
          <legend className="label">Category</legend>
          <div className="grid gap-2 sm:grid-cols-3">
            {Object.entries(DOMAINS).map(([key, label]) => (
              <label key={key} className={`flex cursor-pointer items-center gap-2 rounded-lg border px-3 py-2 text-sm ${category === key ? 'border-sun-400 bg-sun-50 font-medium' : 'border-slate-300 bg-white'}`}>
                <input type="radio" name="category" value={key} checked={category === key} onChange={() => setCategory(key)} />
                {label}
              </label>
            ))}
          </div>
        </fieldset>
        <button className="btn" disabled={!!busy || name.trim().length < 2 || !category}>Create product</button>
        {error && <Alert>{error}</Alert>}
      </form>
    </>
  )
}

function EditProduct({ cid, pid }) {
  const product = useApi(`/api/products/${pid}`)
  if (product.error) return <Alert>{product.error}</Alert>
  if (!product.data) return <span className="spinner" />
  if (product.data.seller_id !== cid) return <Alert>This product belongs to another company.</Alert>
  return <Editor start={product.data} replace={product.set} />
}

const NUMBERS = ['unit_price_inr', 'running_cost_per_year_inr', 'warranty_months', 'lead_time_days']
const pick = (p) => ({
  name: p.name, category: p.category, summary: p.summary, unit: p.unit, price_item: p.price_item, delivery_area: p.delivery_area,
  unit_price_inr: p.unit_price_inr, running_cost_per_year_inr: p.running_cost_per_year_inr,
  warranty_months: p.warranty_months, lead_time_days: p.lead_time_days, values: p.values,
})

function Editor({ start, replace }) {
  const p = start
  const [form, setForm] = useState(() => pick(p))
  const [dirty, setDirty] = useState(false)
  const { busy, error, act } = useAction()
  useEffect(() => { setForm(pick(start)); setDirty(false) }, [start])

  const change = (next) => { setForm(next); setDirty(true) }
  const put = async (body) => {
    const clean = { ...body, ...Object.fromEntries(NUMBERS.map((k) => [k, Number(body[k]) || 0])) }
    const fresh = await api(`/api/products/${p.id}`, clean, 'PUT')
    replace(fresh)
    return fresh
  }
  const saved = () => (dirty ? put(form) : Promise.resolve(p))
  const send = (name, path, body, method) => act(name, async () => { await saved(); replace(await api(path, body, method)) })
  const upload = (key, path, file) => { const body = new FormData(); body.append('file', file); send(key, path, body) }

  const setValue = (slot, key, value) => change({ ...form, values: { ...form.values, [slot]: { ...form.values[slot], [key]: value } } })
  const text = (key) => ({ id: key, className: 'field', value: form[key], onChange: (e) => change({ ...form, [key]: e.target.value }) })
  const number = (key) => ({ ...text(key), type: 'number', min: 0 })
  const remove = () => act('delete', async () => {
    if (!window.confirm(`Delete "${p.name}" and all its files? This cannot be undone.`)) return
    await api(`/api/products/${p.id}`, undefined, 'DELETE')
    go(`#/startup/${p.seller_id}`)
  })

  const listed = p.status === 'listed'
  const labelOf = (key) => p.slots.flatMap((s) => s.fields).find((f) => f.key === key)?.label || key.replaceAll('_', ' ')
  const left = [...p.missing, ...p.company_missing.map((m) => `Company profile: ${m}`)]
  const pct = p.required_total ? Math.round((p.required_done / p.required_total) * 100) : 100

  return (
    <>
      <a className="link text-sm" href={`#/startup/${p.seller_id}`}>Back to {p.seller.company_name}</a>
      <Heading title={p.name} action={<>
        {listed && <a className="btn-plain" href={`#/product/${p.id}`}>See it in the catalogue</a>}
        <button className="btn-plain" onClick={() => act('save', saved)} disabled={!!busy || !dirty}>Save draft</button>
      </>}>
        {listed ? 'Listed in the catalogue. ' : 'Draft: not in the catalogue yet. '}
        Upload the documents below and type the details they state. Each value is looked for in its document.
      </Heading>

      <div className="mb-8 flex flex-wrap items-end gap-6">
        <div className="w-full max-w-md">
          <div className="mb-1 text-sm font-medium">{p.required_done} of {p.required_total} required documents uploaded</div>
          <div className="h-2.5 w-full overflow-hidden rounded-full bg-deep-100" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
            <div className="h-2.5 bg-sun-400" style={{ width: `${pct}%` }} />
          </div>
        </div>
        {listed ? <Tag tone="deep">Listed</Tag> : <Tag>Draft</Tag>}
      </div>

      {p.warnings.length > 0 && (
        <Alert><b>Text in this listing tries to instruct the evaluator.</b> It will be shown to buyers as a warning.
          <ul className="mt-1 list-disc pl-5">{p.warnings.map((w) => <li key={w}>{w}</li>)}</ul></Alert>
      )}

      <section className="mb-8">
        <h2 className="section-title mb-3 border-b border-slate-300 pb-1">Basic details</h2>
        <div className="card grid gap-4 p-5 sm:grid-cols-2">
          <div>
            <label className="label" htmlFor="name">Product name</label>
            <input {...text('name')} maxLength={120} />
          </div>
          <div>
            <label className="label" htmlFor="category">Category</label>
            <select id="category" className="field" value={form.category} disabled={!!busy}
              onChange={(e) => act('save', () => put({ ...form, category: e.target.value }))}>
              {Object.entries(DOMAINS).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
            </select>
            <p className="small mt-1">Changing it saves at once and changes the documents asked for below.</p>
          </div>
          <div className="sm:col-span-2">
            <label className="label" htmlFor="summary">Short description: what it does and where it is used (at least 20 characters)</label>
            <textarea {...text('summary')} className="field h-24" maxLength={3000} />
          </div>
        </div>
      </section>

      <section className="mb-8">
        <h2 className="section-title mb-3 border-b border-slate-300 pb-1">Price and delivery</h2>
        <div className="card grid gap-4 p-5 sm:grid-cols-2 lg:grid-cols-3">
          <div>
            <label className="label" htmlFor="unit_price_inr">Unit price (Rs)</label>
            <input {...number('unit_price_inr')} />
          </div>
          <div>
            <label className="label" htmlFor="unit">Priced</label>
            <input {...text('unit')} maxLength={30} placeholder="per unit" />
          </div>
          <div>
            <label className="label" htmlFor="running_cost_per_year_inr">Yearly running cost (Rs)</label>
            <input {...number('running_cost_per_year_inr')} />
          </div>
          <div className="sm:col-span-2 lg:col-span-3">
            <label className="label" htmlFor="price_item">Closest reference item, so the price can be compared</label>
            <datalist id="items">{p.items.map((i) => <option key={i} value={i} />)}</datalist>
            <input {...text('price_item')} list="items" maxLength={120} placeholder="Pick from the list where it fits" />
          </div>
          <div>
            <label className="label" htmlFor="warranty_months">Warranty (months)</label>
            <input {...number('warranty_months')} />
          </div>
          <div>
            <label className="label" htmlFor="lead_time_days">Delivery time (days)</label>
            <input {...number('lead_time_days')} />
          </div>
          <div>
            <label className="label" htmlFor="delivery_area">Delivers to</label>
            <input {...text('delivery_area')} maxLength={200} placeholder="For example: all of Tamil Nadu" />
          </div>
        </div>
      </section>

      <section className="mb-8">
        <h2 className="section-title mb-3 border-b border-slate-300 pb-1">Photos</h2>
        <div className="card p-5">
          <div className="flex flex-wrap gap-4">
            {p.photos.map((f, i) => (
              <figure key={f} className="w-40">
                <img src={fileUrl(p.id, f)} alt={`Photo ${i + 1} of ${p.name}`} className="h-28 w-40 rounded-lg border border-slate-200 object-cover" />
                <button className="link mt-1 text-sm" onClick={() => send('photo', `/api/products/${p.id}/photos/${i}`, undefined, 'DELETE')} disabled={!!busy}>Remove</button>
              </figure>
            ))}
            {p.photos.length < 4 && (
              <label className="flex h-28 w-40 cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed border-slate-300 text-sm text-deep-700 hover:border-sun-400">
                {busy === 'photo' ? <><span className="spinner" /> Uploading</> : 'Add a photo'}
                <input type="file" className="sr-only" accept=".jpg,.jpeg,.png"
                  onChange={(e) => { if (e.target.files[0]) upload('photo', `/api/products/${p.id}/photos`, e.target.files[0]); e.target.value = '' }} />
              </label>
            )}
          </div>
          <p className="small mt-3">Up to 4 photos, JPG or PNG, up to 5 MB each. The first one is shown in the catalogue.</p>
        </div>
      </section>

      {p.sections.map((name) => (
        <section key={name} className="mb-8">
          <h2 className="section-title mb-3 border-b border-slate-300 pb-1">{name}</h2>
          {p.slots.filter((s) => s.section === name).map((slot) => (
            <DocumentSlot key={slot.key} slot={slot} href={slot.file ? fileUrl(p.id, slot.file) : ''} values={form.values[slot.key]}
              busy={busy === slot.key} labelOf={labelOf} onFile={(f) => upload(slot.key, `/api/products/${p.id}/files/${slot.key}`, f)}
              onValue={(k, v) => setValue(slot.key, k, v)} />
          ))}
        </section>
      ))}

      {error && <Alert>{error}</Alert>}
      <div className="border-t border-slate-300 pt-4">
        {left.length > 0 && (
          <div className="mb-3 max-w-3xl">
            <div className="text-sm font-semibold">
              {listed ? `Missing from this listing (${left.length})` : `Still missing before it can be listed (${left.length})`}{dirty ? ', as last saved' : ''}:
            </div>
            <ul className="list-disc pl-5 text-sm">{left.map((m) => <li key={m}>{m}</li>)}</ul>
            {listed && p.sample && <p className="small mt-1">Sample products were listed as the demo data has them. A new product is listed only when nothing is missing.</p>}
          </div>
        )}
        <div className="flex flex-wrap items-center gap-3">
          {listed ? (
            <button className="btn-plain" onClick={() => send('unpublish', `/api/products/${p.id}/unpublish`, {})} disabled={!!busy}>Take it out of the catalogue</button>
          ) : (
            <button className="btn" onClick={() => send('publish', `/api/products/${p.id}/publish`, {})} disabled={!!busy || (left.length > 0 && !dirty)}>Publish to catalogue</button>
          )}
          {dirty && <span className="small">Unsaved changes are saved when you publish or upload.</span>}
          <button className="link ml-auto text-sm" onClick={remove} disabled={!!busy}>Delete this product</button>
        </div>
      </div>
    </>
  )
}
