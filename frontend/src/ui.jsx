import { useEffect, useState } from 'react'
import { api, docUrl } from './api.js'

export const lakh = (value) => (value == null ? 'not given' : `Rs ${(value / 100000).toFixed(2)} lakh`)
export const rupees = (value) => `Rs ${Math.round(value).toLocaleString('en-IN')}`
export const LEVELS = ['claim only', 'startup’s own document', 'checked against records', 'independent test or client']
export const DOMAINS = { agriculture: 'Agriculture', education: 'Education', public_safety: 'Public safety', transport: 'Transport', health_care: 'Health care', other: 'Other' }

/* Colour is used only for meaning, and always with a word. */
const TONES = {
  green: 'border-green-700 bg-green-50 text-green-900', red: 'border-red-700 bg-red-50 text-red-900',
  amber: 'border-orange-600 bg-orange-50 text-orange-900', grey: 'border-slate-400 bg-slate-50 text-slate-700',
  deep: 'border-deep-600 bg-deep-50 text-deep-900',
}
export function Tag({ tone = 'grey', children }) {
  return <span className={`tag ${TONES[tone]}`}>{children}</span>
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

const RECORDS = /\.csv$/
export function Source({ pid, sid, file }) {
  if (!file) return <span className="text-slate-500">no file</span>
  if (RECORDS.test(file)) return <span>Record: {file.replace(RECORDS, '').replaceAll('_', ' ')}</span>
  return <a className="link" href={docUrl(pid, sid, file)} target="_blank" rel="noreferrer">{file}</a>
}

export function Heading({ title, children, action }) {
  return (
    <div className="mb-6 flex flex-wrap items-start justify-between gap-4 border-b border-slate-200 pb-4">
      <div>
        <h1 className="page-title">{title}</h1>
        {children && <p className="small mt-1 max-w-3xl">{children}</p>}
      </div>
      {action && <div className="flex flex-wrap gap-2">{action}</div>}
    </div>
  )
}

export function Alert({ tone = 'red', children }) {
  return <div className={`mb-4 border-l-4 px-3 py-2 text-sm ${TONES[tone]}`}>{children}</div>
}

export function NoRun({ run, pid }) {
  if (!run.error) return <p className="small"><span className="spinner" /> Loading results...</p>
  return <Alert tone="amber">{run.error}. <a className="link" href={`#/p/${pid}/checks`}>Go to Run checks</a></Alert>
}

export function useApi(path) {
  const [state, setState] = useState({ path, data: null, error: null })
  const [tick, setTick] = useState(0)
  useEffect(() => {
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
