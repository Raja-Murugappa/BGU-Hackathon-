import { useEffect, useState } from 'react'
import { api, docUrl } from '../api.js'
import { Alert, Heading, Tag, rupees, useAction, useApi } from '../ui.jsx'

const EDGE = { grey: 'border-l-slate-400', deep: 'border-l-deep-600', green: 'border-l-green-700', red: 'border-l-red-700', amber: 'border-l-orange-600' }
const STATUS = {
  'Not uploaded': 'grey', Uploaded: 'deep', Verified: 'green', 'Problem found': 'red', 'Needs manual check': 'amber',
}

export default function Application({ sid }) {
  const app = useApi(`/api/portal/applications/${sid}`)
  if (app.error) return <Alert>{app.error}</Alert>
  if (!app.data) return <span className="spinner" />
  return <Form key={app.data.submitted ? 'done' : 'draft'} start={app.data} replace={app.set} />
}

function Form({ start, replace }) {
  const [form, setForm] = useState(() => pick(start))
  const [dirty, setDirty] = useState(false)
  const { busy, error, act } = useAction()
  const app = start
  const locked = app.submitted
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
      <a className="link text-sm" href={`#/portal/${app.problem_id}`}>Back to the problem</a>
      <Heading title={app.company_name} action={!locked && <button className="btn-plain" onClick={save} disabled={!!busy || !dirty}>Save draft</button>}>
        Application for: {app.problem_title}. {locked ? 'Submitted. The files can no longer be changed.' : 'You can replace any file until you submit.'}
      </Heading>

      <div className="mb-6 max-w-xl">
        <div className="mb-1 text-sm font-medium">{app.required_done} of {app.required_total} required documents uploaded</div>
        <div className="h-2.5 w-full bg-deep-100" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
          <div className="h-2.5 bg-sun-400" style={{ width: `${pct}%` }} />
        </div>
      </div>

      {sections.map(([name, slots]) => (
        <section key={name} className="mb-8">
          <h2 className="section-title mb-3 border-b border-slate-300 pb-1">{name}</h2>
          {name === 'Company details' && <Company app={app} form={form} change={change} locked={locked} />}
          {name === 'Cost' && <Cost app={app} form={form} change={change} locked={locked} />}
          {slots.map((slot) => (
            <Slot key={slot.key} app={app} slot={slot} values={form.values[slot.key] || {}} locked={locked}
              busy={busy === slot.key} onFile={(f) => upload(slot.key, f)} onValue={(k, v) => setValue(slot.key, k, v)} />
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
              <div className="text-sm font-semibold">Still missing before you can submit ({app.missing.length}):</div>
              <ul className="list-disc pl-5 text-sm">{app.missing.map((m) => <li key={m}>{m}</li>)}</ul>
            </div>
          )}
          <button className="btn" onClick={submit} disabled={!!busy || app.missing.length > 0}>Submit application</button>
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

function Slot({ app, slot, values, locked, busy, onFile, onValue }) {
  const tone = STATUS[slot.status] || 'grey'
  return (
    <div className={`mb-3 border border-l-4 border-slate-300 bg-white p-4 ${EDGE[tone]}`}>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <div className="font-semibold">{slot.title} {slot.required ? <span className="small font-normal">(required)</span> : <span className="small font-normal">(optional)</span>}</div>
          <p className="text-sm">{slot.question}</p>
          <p className="small">{slot.why_needed}</p>
        </div>
        <span className="shrink-0 whitespace-nowrap"><Tag tone={tone}>{slot.status}</Tag></span>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-3 text-sm">
        {slot.file && <a className="link" href={docUrl(app.problem_id, app.id, slot.file)} target="_blank" rel="noreferrer">{slot.file}</a>}
        {!locked && (
          <label className="btn-plain cursor-pointer">
            {busy ? <><span className="spinner" /> Uploading</> : slot.file ? 'Replace file' : 'Upload file'}
            <input type="file" className="sr-only" accept=".pdf,.jpg,.jpeg,.png"
              onChange={(e) => { if (e.target.files[0]) onFile(e.target.files[0]); e.target.value = '' }} />
          </label>
        )}
        <span className="small">PDF, JPG or PNG, up to 10 MB</span>
      </div>
      {slot.fields.length > 0 && (
        <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {slot.fields.map((f) => (
            <div key={f.key}>
              <label className="label" htmlFor={`${slot.key}-${f.key}`}>{f.label}</label>
              <input id={`${slot.key}-${f.key}`} className="field" disabled={locked} value={values[f.key] || ''} onChange={(e) => onValue(f.key, e.target.value)} />
            </div>
          ))}
        </div>
      )}
      {Object.entries(slot.values).filter(([k]) => !slot.fields.some((f) => f.key === k)).map(([k, v]) => (
        <p key={k} className="small mt-2">Also typed for this document: {label(app, k)}: {v}</p>
      ))}
      {slot.notes.length > 0 && <ul className="mt-3 list-disc pl-5 text-sm text-red-800">{slot.notes.map((n) => <li key={n}>{n}</li>)}</ul>}
    </div>
  )
}
