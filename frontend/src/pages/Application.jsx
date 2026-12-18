import { useEffect, useState } from 'react'
import { api, docUrl } from '../api.js'
import { useUser } from '../session.js'
import { Alert, DocumentSlot, Heading, rupees, useAction, useApi, Loading } from '../ui.jsx'

export default function Application({ sid }) {
  const app = useApi(`/api/portal/applications/${sid}`)
  if (app.error) return <Alert>{app.error}</Alert>
  if (!app.data) return <Loading />
  return <Form key={app.data.submitted ? 'done' : 'draft'} start={app.data} replace={app.set} />
}

function Form({ start, replace }) {
  const [form, setForm] = useState(() => pick(start))
  const [dirty, setDirty] = useState(false)
  const { busy, error, act } = useAction()
  const app = start
  const officer = useUser()?.role === 'government'
  const locked = app.submitted || officer                 // an officer reads an application, only the company changes it
  useEffect(() => { setForm(pick(start)); setDirty(false) }, [start])

  const change = (next) => { setForm(next); setDirty(true) }
  const saved = async () => {
    if (!dirty || locked) return app
    const fresh = await api(`/api/portal/applications/${app.id}`, form, 'PUT')
    replace(fresh)
    return fresh
  }
  const save = () => act('save', saved)
  const upload = (slot, file) => act(slot, async () => {
    await saved()
    const body = new FormData()
    body.append('file', file)
    replace(await api(`/api/portal/applications/${app.id}/files/${slot}`, body))
  })
  const submit = () => act('submit', async () => {
    await saved()
    replace(await api(`/api/portal/applications/${app.id}/submit`, {}))
  })
  const setValue = (slot, key, value) => change({ ...form, values: { ...form.values, [slot]: { ...form.values[slot], [key]: value } } })

  const sections = app.sections.map((name) => [name, app.slots.filter((s) => s.section === name)])
  const pct = app.required_total ? Math.round((app.required_done / app.required_total) * 100) : 100

  return (
    <>
      <a className="link text-sm" href={officer ? `#/p/${app.problem_id}/submissions` : `#/portal/${app.problem_id}`}>{officer ? 'Back to the applications' : 'Back to the problem'}</a>
      <Heading title={app.company_name} action={!locked && <button className="btn-plain" onClick={save} disabled={!!busy || !dirty}>Save draft</button>}>
        Application for: {app.problem_title}. {officer ? 'Read only: officers look at an application, the company changes it.' : locked ? 'Submitted. The files can no longer be changed.' : 'You can replace any file until you submit.'}
      </Heading>

      <div className="mb-6 max-w-xl">
        <div className="mb-1 text-sm font-medium">{app.required_done} of {app.required_total} required documents uploaded</div>
        <div className="h-2.5 w-full overflow-hidden rounded-full bg-deep-100" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
          <div className="h-2.5 bg-sun-400" style={{ width: `${pct}%` }} />
        </div>
      </div>

      {sections.map(([name, slots]) => (
        <section key={name} className="mb-8">
          <h2 className="section-title mb-3 border-b border-slate-300 pb-1">{name}</h2>
          {name === 'Company details' && <Company app={app} form={form} change={change} locked={locked} />}
          {name === 'Cost' && <Cost app={app} form={form} change={change} locked={locked} />}
          {slots.map((slot) => (
            <DocumentSlot key={slot.key} slot={slot} href={docUrl(app.problem_id, app.id, slot.file)} values={form.values[slot.key]}
              locked={locked} busy={busy === slot.key} labelOf={(k) => label(app, k)}
              onFile={(f) => upload(slot.key, f)} onValue={(k, v) => setValue(slot.key, k, v)} />
          ))}
          {name === 'Past work' && (
            <div className="mt-3">
              <label className="label" htmlFor="proposal">Short proposal: what you offer and where it is already in use</label>
              <textarea id="proposal" className="field h-32 max-w-3xl" disabled={locked} maxLength={20000}
                value={form.proposal} onChange={(e) => change({ ...form, proposal: e.target.value })} />
            </div>
          )}
        </section>
      ))}

      {error && <Alert>{error}</Alert>}
      {!locked && (
        <div className="border-t border-slate-300 pt-4">
          {app.missing.length > 0 && (
            <div className="mb-3 max-w-3xl">
              <div className="text-sm font-semibold">Still missing before you can submit ({app.missing.length}){dirty ? ', as last saved' : ''}:</div>
              <ul className="list-disc pl-5 text-sm">{app.missing.map((m) => <li key={m}>{m}</li>)}</ul>
            </div>
          )}
          <button className="btn" onClick={submit} disabled={!!busy || (app.missing.length > 0 && !dirty)}>Submit application</button>
          {dirty && <span className="small ml-3">Unsaved changes are saved when you submit or upload.</span>}
        </div>
      )}
    </>
  )
}

const pick = (a) => ({ company_name: a.company_name, details: a.details, proposal: a.proposal, cost: a.cost, values: a.values })

function Company({ app, form, change, locked }) {
  return (
    <div className="mb-4 grid max-w-3xl gap-3 sm:grid-cols-2">
      {app.company_fields.map((f) => (
        <div key={f.key}>
          <label className="label" htmlFor={f.key}>{f.label}{f.required ? ' (required)' : ''}</label>
          <input id={f.key} className="field" disabled={locked} value={form.details[f.key] || ''}
            onChange={(e) => change({ ...form, details: { ...form.details, [f.key]: e.target.value } })} />
        </div>
      ))}
    </div>
  )
}

function Cost({ app, form, change, locked }) {
  const { one_time: once, running_per_year: yearly } = form.cost
  const set = (part, list) => change({ ...form, cost: { ...form.cost, [part]: list } })
  const edit = (part, list, i, key, value) => set(part, list.map((row, j) => (j === i ? { ...row, [key]: value } : row)))
  const num = (v) => (v === '' ? '' : Math.max(0, Number(v) || 0))
  const total = once.reduce((s, r) => s + (r.qty || 0) * (r.unit_price_inr || 0), 0) + 3 * yearly.reduce((s, r) => s + (r.amount_inr || 0), 0)
  return (
    <div className="mb-4 max-w-4xl">
      <p className="small mb-2">Type the same lines as your cost sheet. Pick an item name from the list where it fits, so the price can be compared with the reference price.</p>
      <datalist id="items">{app.items.map((i) => <option key={i} value={i} />)}</datalist>
      <table className="table mb-2">
        <thead><tr><th>One-time item</th><th className="w-24">Qty</th><th className="w-40">Unit price (Rs)</th><th className="w-16" /></tr></thead>
        <tbody>
          {once.map((r, i) => (
            <tr key={i}>
              <td><input aria-label="Item" list="items" className="field" disabled={locked} value={r.item} onChange={(e) => edit('one_time', once, i, 'item', e.target.value)} /></td>
              <td><input aria-label="Quantity" type="number" min="1" className="field" disabled={locked} value={r.qty} onChange={(e) => edit('one_time', once, i, 'qty', num(e.target.value))} /></td>
              <td><input aria-label="Unit price" type="number" min="0" className="field" disabled={locked} value={r.unit_price_inr} onChange={(e) => edit('one_time', once, i, 'unit_price_inr', num(e.target.value))} /></td>
              <td>{!locked && <button className="link text-sm" onClick={() => set('one_time', once.filter((_, j) => j !== i))}>Remove</button>}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {!locked && <button className="btn-plain mb-4" onClick={() => set('one_time', [...once, { item: '', qty: 1, unit_price_inr: 0 }])}>Add a one-time line</button>}
      <table className="table mb-2">
        <thead><tr><th>Yearly running cost</th><th className="w-40">Amount per year (Rs)</th><th className="w-16" /></tr></thead>
        <tbody>
          {yearly.map((r, i) => (
            <tr key={i}>
              <td><input aria-label="Item" className="field" disabled={locked} value={r.item} onChange={(e) => edit('running_per_year', yearly, i, 'item', e.target.value)} /></td>
              <td><input aria-label="Amount per year" type="number" min="0" className="field" disabled={locked} value={r.amount_inr} onChange={(e) => edit('running_per_year', yearly, i, 'amount_inr', num(e.target.value))} /></td>
              <td>{!locked && <button className="link text-sm" onClick={() => set('running_per_year', yearly.filter((_, j) => j !== i))}>Remove</button>}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {!locked && <button className="btn-plain" onClick={() => set('running_per_year', [...yearly, { item: '', amount_inr: 0 }])}>Add a yearly line</button>}
      <p className="mt-2 text-sm">3-year total: <b>{rupees(total)}</b></p>
    </div>
  )
}

/* The plain-English name of a typed value, taken from whichever document asks for it. */
const label = (app, key) => app.slots.flatMap((s) => s.fields).find((f) => f.key === key)?.label || key.replaceAll('_', ' ')
