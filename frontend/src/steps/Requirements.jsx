import { useState } from 'react'
import { api } from '../api.js'
import { Alert, Heading, Tag, useAction } from '../ui.jsx'

const KINDS = {
  numbers: 'A measured number', document: 'A feature shown in a document', battery: 'Battery life (maths check)',
  licence: 'Licence or certificate', audit: 'Security audit age', lab: 'Test by an accredited lab',
  patent: 'Patent', budget: '3-year cost limit',
}
const METRICS = ['accuracy_pct', 'water_saving_pct', 'sensitivity_pct', 'specificity_pct', 'improvement_pct', 'uptime_pct',
  'update_s', 'alert_latency_s', 'min_ram_gb', 'battery_hours', 'battery_months', 'offline', 'consent', 'parental_consent',
  'api', 'audio', 'abdm', 'human_review', 'human_final', 'data_region', 'languages_include', 'syllabus']
const DEFAULTS = {
  numbers: [{ metric: 'accuracy_pct', op: 'min', value: 90 }], document: [],
  battery: [{ metric: 'battery_hours', op: 'min', value: 8 }], audit: [{ metric: 'audit_age_months', op: 'max', value: 12 }],
  budget: [{ metric: 'tco_3yr_inr', op: 'max', value: 2000000 }], licence: [], lab: [], patent: [],
}
const SOURCE = { department: 'From the statement', domain_pack: 'Usual rule for this domain', ai_suggestion: 'Suggested', officer: 'Added by officer' }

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
  const applied = project.startups.length

  const edit = (key, changes) => { setCards((list) => list.map((c) => (c.key === key ? { ...c, ...changes } : c))); setDirty(true) }
  const remove = (key) => { setCards((list) => list.filter((c) => c.key !== key)); setDirty(true) }
  const add = () => {
    counter += 1
    setCards((list) => [...list, { key: `new${counter}`, id: '', type: 'goal', text: '', priority: 'must', source: 'officer',
      kind: 'document', conditions: [], licence_type: '', weight: 10, proof_needed: [] }])
    setDirty(true)
  }
  async function save() {
    const saved = await api(`/api/problems/${project.id}/cards`, { cards: cards.map(({ key, ...c }) => forServer(c)) }, 'PUT')
    update(saved)
    setCards(withKeys(saved.cards))
    setDirty(false)
  }
  const publish = () => act('publish', async () => {
    if (dirty) await save()
    update(await api(`/api/problems/${project.id}/publish`, {}))
  })

  return (
    <>
      <Heading title="Requirements and documents"
        action={<>
          <button className="btn-plain" onClick={() => act('save', save)} disabled={!dirty || !!busy}>{busy === 'save' ? 'Saving...' : dirty ? 'Save changes' : 'Saved'}</button>
          <button className="btn" onClick={publish} disabled={!!busy || !cards.length || (project.status === 'published' && !dirty)}>
            {project.status === 'published' && !dirty ? 'Published' : 'Approve and publish'}</button>
        </>}>
        Edit, add or remove requirements. Saving makes the list of documents again. Publishing opens the problem to startups on the portal.
      </Heading>
      {project.engine_note && <Alert tone="amber">{project.engine_note}</Alert>}
      {project.status === 'published' && applied > 0 && <Alert tone="amber">{applied} startup(s) have applied. Changing the requirements unpublishes the problem until you publish again, and earlier results are cleared.</Alert>}
      {error && <Alert>{error}</Alert>}

      <h2 className="section-title mb-2">Requirements ({cards.length})</h2>
      <datalist id="metrics">{METRICS.map((m) => <option key={m} value={m} />)}</datalist>
      <div className="border-t border-slate-300">
        {cards.map((card) => <CardEditor key={card.key} card={card} edit={(c) => edit(card.key, c)} remove={() => remove(card.key)} />)}
      </div>
      <button className="btn-plain mt-3" onClick={add}>Add a requirement</button>
      <p className="small mt-3">Always checked as well: {gates.map((g) => g.text).join('; ')}.</p>

      <h2 className="section-title mb-1 mt-8">Documents startups will be asked for ({project.slots.length})</h2>
      <p className="small mb-2">{dirty ? 'Save to update this list.' : 'Made from the requirements above. One document can prove more than one requirement.'}</p>
      <table className="table">
        <thead><tr><th>Document</th><th>Section</th><th>Needed</th><th>Startup also types</th><th>Proves</th></tr></thead>
        <tbody>
          {project.slots.map((s) => (
            <tr key={s.key}>
              <td className="font-medium">{s.title}</td><td>{s.section}</td>
              <td>{s.required ? <Tag tone="navy">Required</Tag> : 'Optional'}</td>
              <td>{s.fields.map((f) => f.label).join(', ') || '-'}</td>
              <td>{s.requirements.join('; ')}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  )
}

function CardEditor({ card, edit, remove }) {
  const condition = (i, changes) => edit({ conditions: card.conditions.map((c, j) => (j === i ? { ...c, ...changes } : c)) })
  const changeKind = (kind) => edit({ kind, conditions: DEFAULTS[kind], licence_type: kind === 'licence' ? card.licence_type || 'AIS-140' : '' })
  const fixedMetric = ['budget', 'audit'].includes(card.kind)

  return (
    <div className="grid gap-3 border-b border-slate-300 py-4 md:grid-cols-[1fr_220px]">
      <div className="min-w-0 space-y-2">
        <input className="field font-medium" aria-label="Requirement" value={card.text} maxLength={300} placeholder="One plain sentence: what must the solution do?"
          onChange={(e) => edit({ text: e.target.value })} />
        <div className="flex flex-wrap items-center gap-3 text-sm">
          <select className="field !w-auto" aria-label="How it is checked" value={card.kind} onChange={(e) => changeKind(e.target.value)}>
            {Object.entries(KINDS).map(([k, label]) => <option key={k} value={k}>{label}</option>)}
          </select>
          {card.kind === 'licence' && (
            <select className="field !w-auto" aria-label="Licence type" value={card.licence_type} onChange={(e) => edit({ licence_type: e.target.value })}>
              <option>AIS-140</option><option>CDSCO</option>
            </select>
          )}
          <span className="small">{SOURCE[card.source] || card.source}</span>
        </div>
        {!['licence', 'lab', 'patent'].includes(card.kind) && (
          <div className="space-y-1">
            {card.conditions.map((c, i) => (
              <div key={i} className="flex flex-wrap items-center gap-2 text-sm">
                <span className="small w-20">{card.kind === 'budget' ? 'Max rupees' : 'Pass if'}</span>
                {!fixedMetric && <input className="field min-w-[9rem] flex-1" list="metrics" value={c.metric} aria-label="Measure" onChange={(e) => condition(i, { metric: e.target.value })} />}
                {!fixedMetric && (
                  <select className="field !w-28" value={c.op} aria-label="Rule" onChange={(e) => condition(i, { op: e.target.value })}>
                    <option value="min">at least</option><option value="max">at most</option><option value="equals">is</option>
                  </select>
                )}
                <input className="field !w-32" value={String(c.value)} aria-label="Value" onChange={(e) => condition(i, { value: e.target.value })} />
                {!fixedMetric && <button className="link text-xs" onClick={() => edit({ conditions: card.conditions.filter((_, j) => j !== i) })}>remove</button>}
              </div>
            ))}
            {['numbers', 'document'].includes(card.kind) && (
              <button className="link text-sm" onClick={() => edit({ conditions: [...card.conditions, { metric: '', op: 'min', value: '' }] })}>Add a pass condition</button>
            )}
          </div>
        )}
      </div>
      <div className="space-y-2 text-sm">
        <select className="field" aria-label="Priority" value={card.priority} onChange={(e) => edit({ priority: e.target.value })}>
          <option value="must">Must have</option><option value="should">Should</option><option value="nice">Nice to have</option>
        </select>
        <label className="flex items-center gap-2">Weight
          <input className="field !w-20" type="number" min="0" max="100" value={card.weight} onChange={(e) => edit({ weight: Number(e.target.value) })} /> points</label>
        <button className="btn-plain" onClick={remove}>Remove requirement</button>
      </div>
    </div>
  )
}
