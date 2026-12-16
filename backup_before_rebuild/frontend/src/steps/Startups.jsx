import { useState } from 'react'
import { api } from '../api.js'
import { go } from '../App.jsx'
import { Alert, DocLink, ENGINES, Heading, useAction, useApi } from '../ui.jsx'

export default function Startups({ project, update }) {
  const [files, setFiles] = useState([])
  const [name, setName] = useState('')
  const [over, setOver] = useState(false)
  const { busy, error, act } = useAction()
  const samples = useApi('/api/samples')

  const pick = (list) => {
    const added = [...list]          // copy now: the browser empties its own list once the input is reset
    setFiles((old) => [...old.filter((o) => !added.some((n) => n.name === o.name)), ...added])
  }
  const upload = () => act('upload', async () => {
    const form = new FormData()
    files.forEach((f) => form.append('files', f))
    form.append('company_name', name)
    update(await api(`/api/projects/${project.id}/startups`, form))
    setFiles([])
    setName('')
  })
  const addSamples = (domain) => act(domain, async () => update(await api(`/api/projects/${project.id}/sample-startups`, { domain })))
  const best = project.domain !== 'other' ? project.domain : null
  const cards = project.cards.filter((c) => c.kind !== 'eligibility')

  return (
    <>
      <Heading step={3} title="Bring in the startups"
        action={<button className="btn" disabled={!project.startups.length || files.length > 0} onClick={() => go(`#/p/${project.id}/agents`)}>Send to the agents →</button>}>
        Upload one startup at a time: datasheet, test reports, cost sheet, licence, proposal and application form.
      </Heading>
      {!project.approved_at && <div className="mb-3"><Alert tone="amber">The requirements are not approved yet. <a className="link" href={`#/p/${project.id}/requirements`}>Approve them</a> before running the agents.</Alert></div>}
      {error && <div className="mb-3"><Alert>{error}</Alert></div>}

      <Needed cards={cards} />

      <div className="grid gap-5 lg:grid-cols-3">
        <div className="panel lg:col-span-2">
          <label onDragOver={(e) => { e.preventDefault(); setOver(true) }} onDragLeave={() => setOver(false)}
            onDrop={(e) => { e.preventDefault(); setOver(false); pick(e.dataTransfer.files) }}
            className={`flex cursor-pointer flex-col items-center rounded-2xl border-2 border-dashed p-8 text-center transition ${over ? 'border-indigo-500 bg-indigo-50' : 'border-slate-300 hover:border-indigo-400'}`}>
            <span className="text-4xl">📂</span>
            <span className="mt-2 font-semibold">Drop a startup’s documents here, or click to choose</span>
            <span className="text-xs text-slate-500">PDF, TXT, MD or JSON, up to 5 MB each. Practice files are in the <code>sample_uploads</code> folder.</span>
            <input type="file" multiple accept=".pdf,.txt,.md,.json" className="hidden" onChange={(e) => { pick(e.target.files); e.target.value = '' }} />
          </label>
          {files.length > 0 && (
            <div className="mt-3 rounded-2xl border-2 border-amber-400 bg-amber-50 p-3">
              <p className="mb-2 text-sm font-bold text-amber-800">⚠ Not uploaded yet. Press the blue button below to read these files.</p>
              <div className="flex flex-wrap gap-1">
                {files.map((f) => (
                  <span key={f.name} className="chip bg-slate-100 text-slate-700">📄 {f.name}
                    <button onClick={() => setFiles(files.filter((x) => x !== f))} className="text-slate-400 hover:text-rose-600">✕</button></span>
                ))}
              </div>
              <div className="mt-3 flex flex-wrap gap-2">
                <input className="field !w-72" placeholder="Company name (read from files if empty)" value={name} onChange={(e) => setName(e.target.value)} />
                <button className="btn" onClick={upload} disabled={!!busy}>{busy === 'upload' ? <><span className="spinner" /> Reading documents...</> : `⬆ Upload and check ${files.length} file(s)`}</button>
              </div>
            </div>
          )}
        </div>
        <div className="panel">
          <h2 className="h2">No files handy?</h2>
          <p className="mb-3 text-xs text-slate-500">Add 4 fictional startups of a domain{best && ' (the highlighted one matches your problem)'}.</p>
          <div className="space-y-2">
            {samples.data?.map((s) => (
              <button key={s.domain} disabled={!!busy} onClick={() => addSamples(s.domain)}
                className={`btn-soft w-full justify-between ${s.domain === best ? '!border-indigo-500 !bg-indigo-50' : ''}`}>
                {s.label}{busy === s.domain ? <span className="spinner" /> : <span>+4</span>}
              </button>
            ))}
          </div>
        </div>
      </div>

      <h2 className="h2 mb-3 mt-6">{project.startups.length} startup(s) in this check</h2>
      <div className="grid gap-4 md:grid-cols-2">
        {project.startups.map((s) => <StartupCard key={s.id} project={project} cards={cards} startup={s} update={update} />)}
      </div>
    </>
  )
}

const FIELDS = [['company_name', 'Company'], ['cin', 'CIN'], ['dpiit_no', 'DPIIT'], ['gstin', 'GSTIN'], ['incorporated', 'Incorporated']]

// What the approved requirements ask every startup to show.
function Needed({ cards }) {
  return (
    <details className="panel mb-4" open>
      <summary className="cursor-pointer text-sm font-semibold">📋 What each startup must show ({cards.length} requirements)</summary>
      <ul className="mt-2 space-y-1 text-sm">
        {cards.map((c) => (
          <li key={c.id}><b className="mr-1 font-mono text-xs">{c.id}</b>{c.text}
            {c.proof_needed.length > 0 && <span className="text-xs text-slate-500"> · proof: {c.proof_needed.join(', ').replaceAll('_', ' ')}</span>}</li>
        ))}
      </ul>
    </details>
  )
}

// Which requirements this startup's files say something about. The agents judge them later.
function Found({ cards, startup }) {
  const answers = Object.fromEntries(startup.answers.map((a) => [a.card_id, a]))
  return (
    <ul className="mt-3 space-y-1 border-t border-slate-100 pt-2 text-xs">
      <li className="font-semibold text-slate-500">What the files mention. The agents judge whether it is proof in step 4.</li>
      {cards.map((c) => {
        const a = answers[c.id]
        const [mark, tone, note] = c.kind === 'budget'
          ? (startup.cost_lines ? ['📄', 'text-slate-500', 'cost lines found'] : ['✕', 'text-rose-700', 'no cost sheet found'])
          : a?.files.length ? ['📄', 'text-slate-500', a.files.join(', ')]
            : a ? ['!', 'text-amber-700', 'claimed, but no proof file'] : ['✕', 'text-rose-700', 'nothing found']
        return <li key={c.id} className="flex gap-2"><span className={`font-bold ${tone}`}>{mark}</span>
          <span><b className="font-mono">{c.id}</b> {c.text} <span className={tone}>({note})</span></span></li>
      })}
    </ul>
  )
}

function StartupCard({ project, cards, startup, update }) {
  const [details, setDetails] = useState(null)
  const { busy, error, act } = useAction()
  const url = `/api/projects/${project.id}/startups/${startup.id}`
  const save = () => act('save', async () => { update(await api(url, details, 'PUT')); setDetails(null) })
  const remove = () => act('remove', async () => update(await api(url, undefined, 'DELETE')))
  const [icon, by] = ENGINES[startup.engine] || []
  const reader = by ? `${icon} Read ${by}` : '📁 Sample answers'

  return (
    <div className="panel rise">
      <div className="flex items-start justify-between gap-2">
        <div>
          <div className="font-bold">{startup.details.company_name}</div>
          <span className="chip bg-slate-100 text-slate-600">{startup.id}</span>{' '}
          <span className="chip bg-slate-100 text-slate-600">{reader}</span>
        </div>
        <div className="flex gap-2 text-xs">
          <button className="link" onClick={() => setDetails(details ? null : { ...startup.details })}>{details ? 'cancel' : 'edit details'}</button>
          <button className="text-slate-400 hover:text-rose-600" onClick={remove} disabled={!!busy}>remove</button>
        </div>
      </div>
      {details ? (
        <div className="mt-3 space-y-2">
          {FIELDS.map(([key, label]) => (
            <div key={key} className="flex items-center gap-2"><span className="w-28 text-xs text-slate-500">{label}</span>
              <input className="field" value={details[key]} onChange={(e) => setDetails({ ...details, [key]: e.target.value })} /></div>
          ))}
          <button className="btn" onClick={save} disabled={!!busy}>Save details</button>
        </div>
      ) : (
        <dl className="mt-3 grid grid-cols-2 gap-x-3 text-xs">
          {FIELDS.slice(1).map(([key, label]) => (
            <div key={key}><dt className="inline text-slate-500">{label}: </dt><dd className={`inline font-medium ${startup.details[key] ? '' : 'text-rose-600'}`}>{startup.details[key] || 'not found'}</dd></div>
          ))}
        </dl>
      )}
      {error && <p className="mt-2 text-sm text-rose-700">{error}</p>}
      {[startup.note, ...startup.warnings].filter(Boolean).map((w) => <p key={w} className="mt-2 text-xs text-amber-700">⚠ {w}</p>)}
      <Found cards={cards} startup={startup} />
      <details className="mt-3 text-sm">
        <summary className="cursor-pointer font-semibold">What was read: {startup.answers.length} claims, {startup.cost_lines} cost lines, {startup.files.length} files</summary>
        <ul className="mt-2 space-y-1 text-xs">
          {startup.answers.map((a) => <li key={a.card_id}><b className="font-mono">{a.card_id}</b> {a.claim} <span className="text-slate-400">({a.files.join(', ') || 'no proof'})</span></li>)}
        </ul>
        <div className="mt-2 flex flex-wrap gap-2 text-xs">{startup.files.map((f) => <DocLink key={f} pid={project.id} sid={startup.id} file={f} />)}</div>
      </details>
    </div>
  )
}
