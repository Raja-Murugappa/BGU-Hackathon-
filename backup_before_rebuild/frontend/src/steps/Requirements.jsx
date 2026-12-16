import { useState } from 'react'
import { api } from '../api.js'
import { go } from '../App.jsx'
import { AGENTS, Alert, ENGINES, Heading, KINDS, useAction } from '../ui.jsx'

const METRICS = ['accuracy_pct', 'water_saving_pct', 'sensitivity_pct', 'specificity_pct', 'improvement_pct', 'uptime_pct',
  'update_s', 'alert_latency_s', 'min_ram_gb', 'battery_hours', 'battery_months', 'offline', 'consent', 'parental_consent',
  'api', 'audio', 'abdm', 'human_review', 'human_final', 'data_region', 'languages_include', 'syllabus']
const DEFAULTS = {
  numbers: [{ metric: 'accuracy_pct', op: 'min', value: 90 }], document: [],
  battery: [{ metric: 'battery_hours', op: 'min', value: 8 }], audit: [{ metric: 'audit_age_months', op: 'max', value: 12 }],
  budget: [{ metric: 'tco_3yr_inr', op: 'max', value: 2000000 }], licence: [], lab: [], patent: [],
}
const SOURCES = { department: ['From your text', 'bg-sky-100 text-sky-800'], domain_pack: ['Hidden rule added', 'bg-violet-100 text-violet-800'],
  ai_suggestion: ['AI suggestion', 'bg-fuchsia-100 text-fuchsia-800'], officer: ['Added by you', 'bg-emerald-100 text-emerald-800'] }
const PRIORITY = { must: 'border-l-rose-500', should: 'border-l-amber-400', nice: 'border-l-slate-300' }

const forServer = (card) => ({
  ...card,
  conditions: card.conditions.map((c) => {
    const raw = String(c.value).trim()
    if (c.op !== 'equals') return { ...c, value: raw !== '' && !Number.isNaN(Number(raw)) ? Number(raw) : raw }
    const word = raw.toLowerCase()
    return { ...c, value: word === 'true' || word === 'yes' ? true : word === 'false' || word === 'no' ? false : raw }
  }),
})
let counter = 0
const withKeys = (cards) => cards.filter((c) => c.kind !== 'eligibility').map((c) => ({ ...c, key: c.id || `k${counter += 1}` }))

export default function Requirements({ project, update }) {
  const [cards, setCards] = useState(() => withKeys(project.cards))
  const [dirty, setDirty] = useState(false)
  const { busy, error, act } = useAction()
  const gates = project.cards.filter((c) => c.kind === 'eligibility')

  const edit = (key, changes) => { setCards((list) => list.map((c) => (c.key === key ? { ...c, ...changes } : c))); setDirty(true) }
  const remove = (key) => { setCards((list) => list.filter((c) => c.key !== key)); setDirty(true) }
  const add = () => {
    counter += 1
    setCards((list) => [...list, { key: `new${counter}`, id: '', type: 'goal', text: '', priority: 'must', source: 'officer',
      kind: 'document', conditions: [], licence_type: '', weight: 10, proof_needed: [] }])
    setDirty(true)
    setTimeout(() => window.scrollTo({ top: document.body.scrollHeight, behavior: 'smooth' }), 50)
  }

  async function save() {
    const saved = await api(`/api/projects/${project.id}/cards`, { cards: cards.map(({ key, ...c }) => forServer(c)) }, 'PUT')
    update(saved)
    setCards(withKeys(saved.cards))
    setDirty(false)
    return saved
  }
  const approve = () => act('approve', async () => {
    if (dirty) await save()
    update(await api(`/api/projects/${project.id}/approve`, {}))
    go(`#/p/${project.id}/startups`)
  })

  const [icon, by] = ENGINES[project.engine] || []
  const engine = by ? `${icon} Written ${by}` : '📁 Sample requirements'

  return (
    <>
      <Heading step={2} title="Design the requirements"
        action={<div className="flex gap-2">
          <button className="btn-soft" onClick={() => act('save', save)} disabled={!dirty || !!busy}>{busy === 'save' ? 'Saving...' : dirty ? 'Save changes' : 'Saved'}</button>
          <button className="btn" onClick={approve} disabled={!!busy || cards.length === 0}>
            {project.approved_at && !dirty ? '✓ Approved · next' : 'Approve as agent goals →'}
          </button>
        </div>}>
        Change anything. Once approved, each card becomes a goal that an agent must prove for every startup.
      </Heading>

      <div className="mb-4 space-y-2">
        <span className="chip bg-slate-900 text-white">{engine}</span>
        {project.engine_note && <Alert tone="amber">{project.engine_note}</Alert>}
        {error && <Alert>{error}</Alert>}
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-[minmax(0,1fr)_340px]">
        <div className="min-w-0 space-y-3">
          <datalist id="metrics">{METRICS.map((m) => <option key={m} value={m} />)}</datalist>
          {cards.map((card) => <CardEditor key={card.key} card={card} edit={(c) => edit(card.key, c)} remove={() => remove(card.key)} />)}
          <button className="w-full rounded-2xl border-2 border-dashed border-slate-300 py-4 text-sm font-semibold text-slate-500 hover:border-indigo-400 hover:text-indigo-700" onClick={add}>
            + Add a requirement
          </button>
          <details className="panel">
            <summary className="cursor-pointer text-sm font-semibold">🔒 {gates.length} legal gates, always checked</summary>
            <ul className="mt-2 space-y-1 text-sm text-slate-600">{gates.map((g) => <li key={g.id}><b className="font-mono">{g.id}</b> {g.text}</li>)}</ul>
          </details>
        </div>

        <aside className="h-max rounded-2xl bg-slate-900 p-4 text-slate-100 lg:sticky lg:top-24 lg:max-h-[calc(100vh-7rem)] lg:overflow-y-auto">
          <h2 className="h2">🎯 Agent goals</h2>
          <p className="mb-3 text-xs text-slate-400">{dirty ? 'Save to update the goals.' : 'What each agent will try to prove.'}</p>
          {project.goals.map((g) => (
            <div key={g.agent} className={`mb-3 ${g.goals.length ? '' : 'opacity-40'}`}>
              <div className="text-sm font-bold">{AGENTS.find((a) => a.name === g.agent)?.icon} {g.agent}</div>
              {g.goals.length === 0 && <div className="text-xs">No goal for this agent</div>}
              <ul className="mt-1 space-y-1 border-l border-slate-700 pl-3">
                {g.goals.map((x, i) => <li key={i} className="text-xs text-slate-300">{x.id && <b className="mr-1 font-mono text-indigo-300">{x.id}</b>}{x.goal}</li>)}
              </ul>
            </div>
          ))}
        </aside>
      </div>
    </>
  )
}

function CardEditor({ card, edit, remove }) {
  const [sourceLabel, sourceColour] = SOURCES[card.source] || SOURCES.department
  const condition = (i, changes) => edit({ conditions: card.conditions.map((c, j) => (j === i ? { ...c, ...changes } : c)) })
  const changeKind = (kind) => edit({ kind, conditions: DEFAULTS[kind], licence_type: kind === 'licence' ? card.licence_type || 'AIS-140' : '' })
  const fixedMetric = ['budget', 'audit'].includes(card.kind)

  return (
    <div className={`panel rise border-l-4 ${PRIORITY[card.priority]}`}>
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <span className="rounded-md bg-slate-900 px-2 py-0.5 font-mono text-xs font-bold text-white">{card.id || 'NEW'}</span>
        <span className={`chip ${sourceColour}`}>{sourceLabel}</span>
        <div className="ml-auto flex overflow-hidden rounded-lg border border-slate-300 text-xs font-semibold">
          {['must', 'should', 'nice'].map((p) => (
            <button key={p} onClick={() => edit({ priority: p })} className={`px-3 py-1 capitalize ${card.priority === p ? 'bg-slate-900 text-white' : 'bg-white text-slate-600'}`}>{p}</button>
          ))}
        </div>
        <button onClick={remove} title="Remove this requirement" className="rounded-lg px-2 py-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600">✕</button>
      </div>
      <input className="field text-base font-semibold" value={card.text} maxLength={300} placeholder="One plain sentence: what must the solution do?"
        onChange={(e) => edit({ text: e.target.value })} />

      <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
        <div>
          <label className="label">How the agent checks it</label>
          <select className="field" value={card.kind} onChange={(e) => changeKind(e.target.value)}>
            {Object.entries(KINDS).filter(([k]) => k !== 'eligibility').map(([k, label]) => <option key={k} value={k}>{label}</option>)}
          </select>
        </div>
        <div>
          <label className="label">Weight: {card.weight} points</label>
          <input type="range" min="0" max="30" value={card.weight} onChange={(e) => edit({ weight: Number(e.target.value) })} className="w-full accent-indigo-600" />
        </div>
      </div>

      {card.kind === 'licence' && (
        <div className="mt-3">
          <label className="label">Licence type</label>
          <select className="field" value={card.licence_type} onChange={(e) => edit({ licence_type: e.target.value })}>
            <option>AIS-140</option><option>CDSCO</option>
          </select>
        </div>
      )}

      {!['licence', 'lab', 'patent'].includes(card.kind) && (
        <div className="mt-3">
          <label className="label">{card.kind === 'budget' ? 'Maximum 3-year cost (rupees)' : 'Pass condition'}</label>
          {card.conditions.map((c, i) => (
            <div key={i} className="mb-1 flex flex-wrap gap-2">
              {!fixedMetric && <input className="field min-w-[9rem] flex-1" list="metrics" value={c.metric} placeholder="measure" onChange={(e) => condition(i, { metric: e.target.value })} />}
              {!fixedMetric && (
                <select className="field !w-32" value={c.op} onChange={(e) => condition(i, { op: e.target.value })}>
                  <option value="min">at least</option><option value="max">at most</option><option value="equals">is</option>
                </select>
              )}
              <input className="field !w-36" value={String(c.value)} onChange={(e) => condition(i, { value: e.target.value })} />
              {!fixedMetric && <button className="px-1 text-slate-400 hover:text-rose-600" onClick={() => edit({ conditions: card.conditions.filter((_, j) => j !== i) })}>✕</button>}
            </div>
          ))}
          {['numbers', 'document'].includes(card.kind) && (
            <button className="text-xs font-semibold text-indigo-700" onClick={() => edit({ conditions: [...card.conditions, { metric: '', op: 'min', value: '' }] })}>+ condition</button>
          )}
        </div>
      )}
    </div>
  )
}
