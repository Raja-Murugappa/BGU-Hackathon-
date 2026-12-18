import { useEffect, useState } from 'react'
import { api, docUrl, fileUrl, openFile } from './api.js'
import STOCK from './productPhotos.json'

export const lakh = (value) => (value == null ? 'not given' : `Rs ${(value / 100000).toFixed(2)} lakh`)
export const rupees = (value) => `Rs ${Math.round(value).toLocaleString('en-IN')}`
export const day = (iso) => new Date(iso).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
export const LEVELS = ['claim only', 'startup’s own document', 'third party, not in any registry', 'accredited lab, confirmed in registry']
export const count = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`
export function Loading() {
  return <p className="small" role="status"><span className="spinner" /> Loading...</p>
}
export const DOMAINS = { agriculture: 'Agriculture', education: 'Education', public_safety: 'Public safety', transport: 'Transport', health_care: 'Health care', other: 'Other' }

/* Colour is used only for meaning, and always with a word. */
const TONES = {
  green: 'border-green-700 bg-green-50 text-green-900', red: 'border-red-700 bg-red-50 text-red-900',
  amber: 'border-orange-600 bg-orange-50 text-orange-900', grey: 'border-slate-400 bg-slate-50 text-slate-700',
  deep: 'border-deep-600 bg-deep-50 text-deep-900',
}
export function Tag({ tone = 'grey', title, children }) {
  return <span className={`tag ${TONES[tone]}`} title={title}>{children}</span>
}

/* One result cell: what it says and which colour. */
export function verdict(cell) {
  if (!cell) return ['Not checked', 'grey']
  if (cell.status === 'met') return cell.evidence_level >= 2 ? ['Met', 'green'] : ['Met, weak proof', 'amber']
  return {
    not_met: ['Not met', 'red'], red_flag: ['Red flag', 'red'], manual: ['Manual check', 'amber'], unanswered: ['No answer', 'grey'],
  }[cell.status]
}
export function Verdict({ cell }) {
  const [text, tone] = verdict(cell)
  return <Tag tone={tone}>{text}</Tag>
}

/* A stored file. It is fetched with the login, because a document is only for officers and the company that sent it. */
export function FileLink({ href, children }) {
  return <a className="link" href={href} target="_blank" rel="noreferrer" onClick={(e) => { e.preventDefault(); openFile(href) }}>{children}</a>
}

const RECORDS = /\.csv$/
export function Source({ pid, sid, file }) {
  if (!file) return <span className="text-slate-500">no file</span>
  if (RECORDS.test(file)) return <span>Record: {file.replace(RECORDS, '').replaceAll('_', ' ')}</span>
  return <FileLink href={docUrl(pid, sid, file)}>{file}</FileLink>
}

export function Heading({ title, children, action }) {
  return (
    <div className="mb-6 border-b border-deep-900 pb-4">
      <div className="grid items-start gap-x-10 gap-y-3 md:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <h1 className="page-title">{title}</h1>
        <div>
          {children && <p className="small max-w-[68ch]">{children}</p>}
          {action && <div className="mt-3 flex flex-wrap gap-2">{action}</div>}
        </div>
      </div>
    </div>
  )
}

export function Alert({ tone = 'red', children }) {
  return <div className={`mb-4 rounded-lg border-l-4 px-4 py-2.5 text-sm ${TONES[tone]}`}>{children}</div>
}

export function NoRun({ run, pid }) {
  if (!run.error) return <p className="small" role="status"><span className="spinner" /> Loading results...</p>
  return <Alert tone="amber">{run.error}. <a className="link" href={`#/p/${pid}/checks`}>Go to Run checks</a></Alert>
}

/* Reads path from the backend. A null path reads nothing yet. */
export function useApi(path) {
  const [state, setState] = useState({ path, data: null, error: null })
  const [tick, setTick] = useState(0)
  useEffect(() => {
    if (!path) return undefined
    let live = true
    api(path).then((data) => live && setState({ path, data, error: null }))
      .catch((e) => live && setState({ path, data: null, error: e.message }))
    return () => { live = false }
  }, [path, tick])
  const current = state.path === path ? state : { data: null, error: null }
  return { ...current, reload: () => setTick((t) => t + 1), set: (data) => setState({ path, data, error: null }) }
}

export function useAction() {
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  async function act(name, work) {
    setBusy(name)
    setError('')
    try { return await work() } catch (e) { setError(e.message) } finally { setBusy('') }
    return undefined
  }
  return { busy, error, act }
}

/* ---------- documents, products and companies ---------- */

export const STATUS = { 'Not uploaded': 'grey', Uploaded: 'deep', Verified: 'green', 'Problem found': 'red', 'Needs manual check': 'amber' }
const EDGE = { grey: 'border-l-slate-400', deep: 'border-l-deep-600', green: 'border-l-green-700', red: 'border-l-red-700', amber: 'border-l-orange-600' }

/* One document to upload, with the details typed from it. Used by applications, products and the company profile. */
export function DocumentSlot({ slot, href, values = {}, locked, busy, onFile, onValue, labelOf }) {
  const tone = STATUS[slot.status] || 'grey'
  const extra = Object.entries(slot.values || {}).filter(([k]) => !slot.fields.some((f) => f.key === k))
  return (
    <div data-slot={slot.key} className={`card mb-3 border-l-4 p-5 ${EDGE[tone]}`}>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <div className="font-semibold">{slot.title} <span className="small font-normal">({slot.required ? 'required' : 'optional'})</span></div>
          <p className="text-sm">{slot.question}</p>
          {slot.why_needed && <p className="small">{slot.why_needed}</p>}
        </div>
        <span className="shrink-0 whitespace-nowrap"><Tag tone={tone}>{slot.status}</Tag></span>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-3 text-sm">
        {slot.file && <FileLink href={href}>{slot.file}</FileLink>}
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
      {extra.map(([k, v]) => <p key={k} className="small mt-2">Also typed for this document: {labelOf ? labelOf(k) : k}: {v}</p>)}
      {slot.notes.length > 0 && <ul className="mt-3 list-disc pl-5 text-sm text-red-800">{slot.notes.map((n) => <li key={n}>{n}</li>)}</ul>}
    </div>
  )
}

/* Simple drawings, one per category, in the site colours. Shown only when a product has no photo of its own,
   and labelled "Illustration" so nobody takes it for a photo of the product. */
const INK = '#0f4c57', SUN = '#f6c431', MIST = '#d2e8eb', PALE = '#edf6f7'
const ART = {
  transport: (
    <>
      <line x1="12" y1="84" x2="148" y2="84" stroke={MIST} strokeWidth="2" />
      <rect x="26" y="36" width="98" height="40" rx="8" fill="#fffefa" stroke={INK} strokeWidth="2.5" />
      {[34, 56, 78].map((x) => <rect key={x} x={x} y="43" width="18" height="14" rx="2" fill={MIST} />)}
      <rect x="100" y="43" width="18" height="20" rx="2" fill={MIST} />
      <rect x="26" y="64" width="98" height="5" fill={SUN} />
      <circle cx="48" cy="77" r="7" fill={INK} /><circle cx="104" cy="77" r="7" fill={INK} />
      <circle cx="48" cy="77" r="2.5" fill={MIST} /><circle cx="104" cy="77" r="2.5" fill={MIST} />
      <path d="M128 34 C120 25 117 20 117 16 a11 11 0 0 1 22 0 c0 4 -3 9 -11 18z" fill={SUN} stroke={INK} strokeWidth="2" />
      <circle cx="128" cy="16" r="4" fill={INK} />
    </>
  ),
  agriculture: (
    <>
      <rect x="0" y="62" width="160" height="38" fill="#f3e7c6" />
      {[[20, 72], [44, 86], [70, 76], [128, 88], [146, 72]].map(([x, y]) => <circle key={x} cx={x} cy={y} r="1.8" fill="#d9c48f" />)}
      <path d="M58 62 V34" stroke={INK} strokeWidth="2.5" />
      <ellipse cx="48" cy="42" rx="11" ry="5" transform="rotate(-25 48 42)" fill="#17616d" />
      <ellipse cx="68" cy="36" rx="11" ry="5" transform="rotate(25 68 36)" fill="#17616d" />
      <rect x="96" y="34" width="12" height="46" rx="3" fill="#fffefa" stroke={INK} strokeWidth="2.5" />
      <rect x="91" y="22" width="22" height="15" rx="3" fill={INK} />
      <circle cx="102" cy="29.5" r="3" fill={SUN} />
      <path d="M130 30 C125 37 124 40 124 42 a6 6 0 0 0 12 0 c0 -2 -1 -5 -6 -12z" fill={MIST} stroke={INK} strokeWidth="1.8" />
    </>
  ),
  education: (
    <>
      <path d="M14 56 L34 52 L34 80 L14 84z M34 52 L54 56 L54 84 L34 80z" fill="#fffefa" stroke={INK} strokeWidth="2" strokeLinejoin="round" />
      <rect x="62" y="12" width="44" height="78" rx="7" fill="#fffefa" stroke={INK} strokeWidth="2.5" />
      <rect x="67" y="20" width="34" height="58" rx="2" fill={PALE} />
      <rect x="71" y="26" width="20" height="5" rx="1" fill={SUN} />
      {[38, 46, 54, 62].map((y, i) => <line key={y} x1="71" y1={y} x2={i % 2 ? 90 : 96} y2={y} stroke={MIST} strokeWidth="3" strokeLinecap="round" />)}
      <circle cx="84" cy="84" r="2.5" fill={INK} />
      <path d="M116 42 a12 12 0 0 1 0 18 M123 36 a20 20 0 0 1 0 30" fill="none" stroke={INK} strokeWidth="2.5" strokeLinecap="round" />
    </>
  ),
  public_safety: (
    <>
      <line x1="12" y1="88" x2="148" y2="88" stroke={MIST} strokeWidth="2" />
      <path d="M118 44 L156 26 L156 70z" fill={SUN} opacity=".35" />
      <rect x="34" y="24" width="7" height="64" rx="2" fill={INK} />
      <rect x="34" y="24" width="40" height="6" rx="2" fill={INK} />
      <rect x="66" y="30" width="8" height="10" fill={INK} />
      <rect x="62" y="38" width="50" height="20" rx="4" fill="#fffefa" stroke={INK} strokeWidth="2.5" />
      <rect x="108" y="40" width="12" height="16" rx="2" fill={INK} />
      <circle cx="70" cy="48" r="2.5" fill={SUN} />
    </>
  ),
  health_care: (
    <>
      <rect x="38" y="8" width="84" height="84" rx="6" fill="#072a31" />
      <line x1="80" y1="16" x2="80" y2="84" stroke={MIST} strokeWidth="3" />
      {[26, 36, 46, 56, 66].map((y) => (
        <g key={y} fill="none" stroke={MIST} strokeWidth="2" strokeLinecap="round">
          <path d={`M78 ${y} C66 ${y - 4} 56 ${y} 52 ${y + 9}`} />
          <path d={`M82 ${y} C94 ${y - 4} 104 ${y} 108 ${y + 9}`} />
        </g>
      ))}
      <rect x="88" y="32" width="22" height="18" rx="2" fill="none" stroke={SUN} strokeWidth="2" strokeDasharray="4 3" />
    </>
  ),
  other: (
    <>
      <path d="M50 40 L80 28 L110 40 L80 52z" fill={PALE} stroke={INK} strokeWidth="2.5" strokeLinejoin="round" />
      <path d="M50 40 V74 L80 86 V52z M110 40 V74 L80 86 V52z" fill="#fffefa" stroke={INK} strokeWidth="2.5" strokeLinejoin="round" />
      <path d="M65 34 L95 46 V58" fill="none" stroke={SUN} strokeWidth="5" />
    </>
  ),
}

/* Freely licensed photos of the same kind of thing, for the sample products. They are not pictures of the
   seller's own product, so they are labelled and credited. Files are in public/products. */
export const stockPhoto = (owner) => STOCK[owner]

/* The product's own photo; else its stock photo; else a drawing of its category. Fills its box. */
export function ProductImage({ owner, photo, name, model, category, small }) {
  if (photo) return <img src={fileUrl(owner, photo)} alt={`Photo of ${name}`} className="h-full w-full object-cover" />
  const stock = stockPhoto(owner)
  if (stock) {
    return (
      <div className="relative h-full w-full">
        <img src={`/products/${stock.file}`} alt={stock.shows} loading="lazy" className="h-full w-full object-cover" />
        {!small && <span className="absolute bottom-0 right-0 bg-slate-900/70 px-1.5 text-[11px] text-white">Representative photo</span>}
      </div>
    )
  }
  return (
    <div className="relative h-full w-full bg-sun-50" role="img" aria-label={`Illustration of a ${(DOMAINS[category] || 'product').toLowerCase()} product: ${name}`}>
      <svg viewBox="0 0 160 100" className="h-full w-full p-2" preserveAspectRatio="xMidYMid meet" aria-hidden="true">{ART[category] || ART.other}</svg>
      {!small && model && <span className="absolute bottom-2 left-2 rounded-md border border-slate-200 bg-white px-2 py-0.5 text-xs font-semibold text-deep-800">{model}</span>}
      {!small && <span className="absolute right-2 top-1.5 text-[11px] text-slate-600">Illustration</span>}
    </div>
  )
}

/* One word for what the records say about a company. */
export function companyStatus(company) {
  if (company.debarred) return ['On the debarment list', 'red']
  if (company.verified) return ['Verified with records', 'green']
  if (company.badges.some((b) => b.tone === 'grey')) return ['Numbers not given yet', 'grey']
  return ['Manual check needed', 'amber']
}

/* The four record checks of a company, with the reason under each when asked for. */
export function CompanyBadges({ badges, reasons }) {
  if (!reasons) return <div className="flex flex-wrap gap-1.5">{badges.map((b) => <Tag key={b.check} tone={b.tone} title={b.reason}>{b.label}</Tag>)}</div>
  return (
    <ul className="space-y-2.5">
      {badges.map((b) => (
        <li key={b.check} className="text-sm">
          <Tag tone={b.tone}>{b.label}</Tag>
          <div className="small mt-0.5">{b.reason}</div>
        </li>
      ))}
    </ul>
  )
}

/* A department's choice of a product: a small yellow-edged line. */
export function ChosenBy({ department, problem, date }) {
  return (
    <div className="border-t border-slate-200 pt-2 text-sm">
      <span className="font-semibold text-deep-900">Chosen by {department}</span>
      {(problem || date) && <span className="small block">{problem}{problem && date ? ' · ' : ''}{date && day(date)}</span>}
    </div>
  )
}
