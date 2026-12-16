import { useEffect, useState } from 'react'
import { api, docUrl } from './api.js'

export const lakh = (value) => (value == null ? 'not given' : `Rs ${(value / 100000).toFixed(2)} lakh`)
export const rupees = (value) => `Rs ${Math.round(value).toLocaleString('en-IN')}`
export const LEVELS = ['claimed only', 'documented', 'cross-checked', 'independently tested']

/* Status is always shown with an icon and a word, never colour alone. */
export const STATUS = {
  met: { label: 'Met', icon: '✓', colour: 'border-emerald-300 bg-emerald-50 text-emerald-900' },
  not_met: { label: 'Not met', icon: '!', colour: 'border-amber-300 bg-amber-50 text-amber-900' },
  red_flag: { label: 'Red flag', icon: '⚑', colour: 'border-rose-300 bg-rose-50 text-rose-900' },
  unanswered: { label: 'Unanswered', icon: '–', colour: 'border-slate-200 bg-slate-50 text-slate-500' },
}

// Who produced the cards or a reading: an AI service, the built-in rules or the sample data.
export const ENGINES = {
  claude: ['✨', 'by Claude'], groq: ['✨', 'by Groq'], rules: ['⚙️', 'by built-in rules'],
}

export const KINDS = {
  numbers: 'A measured number', document: 'A feature shown in a document', battery: 'Battery physics',
  licence: 'Licence or certificate', audit: 'Security audit age', lab: 'Accredited lab test',
  patent: 'Patent check', budget: '3-year budget', eligibility: 'Government records',
}
export const AGENTS = [
  { name: 'Intake agent', icon: '📥', does: 'Links claims to requirements' },
  { name: 'Record agent', icon: '🏛️', does: 'Company, DPIIT, GST, blacklist' },
  { name: 'Spec and cost agent', icon: '📐', does: 'Specs, physics, 3-year cost' },
  { name: 'Patent agent', icon: '📜', does: 'Owner, status, relevance' },
  { name: 'Skeptic agent', icon: '🕵️', does: 'Fakes, mismatches, tricks' },
  { name: 'Scoring', icon: '🧮', does: 'Plain code, no AI' },
  { name: 'Report agent', icon: '📝', does: 'Reasons from verified facts' },
]

export function Status({ status }) {
  return <span className={`chip border ${STATUS[status].colour}`}>{STATUS[status].icon} {STATUS[status].label}</span>
}

export function DocLink({ pid, sid, file }) {
  if (!file) return <span className="text-slate-400">no file</span>
  if (!/\.(pdf|txt|md|json)$/i.test(file) || file.endsWith('.csv')) return <span className="font-medium">{file}</span>
  return <a className="link" href={docUrl(pid, sid, file)} target="_blank" rel="noreferrer">{file}</a>
}

export function Heading({ step, title, children, action }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        {step && <div className="text-xs font-bold uppercase tracking-widest text-indigo-600">Step {step} of 6</div>}
        <h1 className="text-2xl font-extrabold tracking-tight">{title}</h1>
        {children && <p className="max-w-2xl text-sm text-slate-600">{children}</p>}
      </div>
      {action}
    </div>
  )
}

export function Alert({ tone = 'red', children }) {
  const tones = { red: 'border-rose-300 bg-rose-50 text-rose-800', amber: 'border-amber-300 bg-amber-50 text-amber-900', blue: 'border-indigo-200 bg-indigo-50 text-indigo-900' }
  return <div className={`rounded-xl border px-4 py-3 text-sm ${tones[tone]}`}>{children}</div>
}

/* Load data from the API. */
// Shown by the evidence and decision screens until the last run has loaded.
export function NoRun({ run, pid }) {
  if (!run.error) return <span className="spinner" />
  return <Alert tone="amber">{run.error} <a className="link" href={`#/p/${pid}/agents`}>Run the agents</a></Alert>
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

/* Run an action with a busy flag and an error message. */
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
