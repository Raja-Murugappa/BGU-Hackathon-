import { useState } from 'react'
import { go } from '../App.jsx'
import { api } from '../api.js'
import { Alert, Heading, LEVELS, NoRun, Source, Tag, Verdict, count, day, lakh, rupees, useAction, useApi } from '../ui.jsx'

const PRIORITY = { must: 'Must', should: 'Should', nice: 'Nice' }

export default function Results({ project, sid }) {
  const run = useApi(`/api/problems/${project.id}/run`)
  const [open, setOpen] = useState(null)
  if (!run.data) return <NoRun run={run} pid={project.id} />
  const { cards, results, patent_checks: checks } = run.data
  const inpass = { pid: project.id, checks, reload: run.reload }
  const title = (id) => (id === 'GENERAL' ? 'General' : cards.find((c) => c.id === id)?.text || id)
  const startup = results.find((r) => r.startup_id === sid)
  if (startup) return <Detail pid={project.id} r={startup} title={title} inpass={inpass} notes={run.data.investigations?.[sid]} />

  const passed = results.filter((r) => !r.rejected).length
  const flags = results.reduce((s, r) => s + r.red_flags.length, 0)
  const manual = results.reduce((s, r) => s + r.manual_checks.length, 0)
  const verified = results.reduce((s, r) => s + r.verified_claims, 0)
  const claims = results.reduce((s, r) => s + r.claims, 0)
  const general = results.flatMap((r) => r.findings.filter((f) => f.card_id === 'GENERAL' && f.status !== 'met').map((f) => ({ ...f, who: r })))
  const cell = open && { card: cards.find((c) => c.id === open.card), r: results.find((r) => r.startup_id === open.sid) }

  return (
    <>
      <Heading title="Evidence" action={<button className="btn" onClick={() => go(`#/p/${project.id}/decision`)}>Go to the decision</button>}>
        {passed} of {results.length} startups passed every must-have requirement. {count(flags, 'red flag')}, {count(manual, 'item needs', 'items need')} a manual check,
        {' '}{verified} of {claims} claims checked against records or independent documents.
      </Heading>

      <h2 className="section-title mb-2">Shortlist</h2>
      <table className="table mb-8">
        <thead><tr><th>Rank</th><th>Startup</th><th>Result</th><th className="text-right">Score</th><th>Red flags</th><th>Manual checks</th></tr></thead>
        <tbody>
          {results.map((r) => (
            <tr key={r.startup_id}>
              <td>{r.rank ?? '–'}</td>
              <td><a className="link font-medium" href={`#/p/${project.id}/results/${r.startup_id}`}>{r.company_name}</a>{r.label && <div><Tag tone="amber">{r.label}</Tag></div>}</td>
              <td>{r.rejected
                ? <><Tag tone="red">Rejected</Tag> {r.gate_failures[0].requirement}{r.gate_failures.length > 1 ? ` (+${r.gate_failures.length - 1} more)` : ''}</>
                : <Tag tone="green">Passes all must-haves</Tag>}</td>
              <td className="whitespace-nowrap text-right tabular-nums">{r.score} / {r.max_points}</td>
              <td>{r.red_flags.length ? r.red_flags[0].reason : 'None'}{r.red_flags.length > 1 ? ` (+${r.red_flags.length - 1})` : ''}</td>
              <td>{r.manual_checks.length || 'None'}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <h2 className="section-title mb-1">Requirement by requirement</h2>
      <p className="small mb-2">Select a result to see the document or record behind it.</p>
      <div className="overflow-x-auto">
        <table className="table">
          <thead><tr><th className="min-w-[260px]">Requirement</th>{results.map((r) => <th key={r.startup_id}>{r.company_name}</th>)}</tr></thead>
          <tbody>
            {cards.map((c) => (
              <tr key={c.id}>
                <td>{c.text} <span className="small">({PRIORITY[c.priority]})</span></td>
                {results.map((r) => (
                  <td key={r.startup_id}>
                    {r.cells[c.id]
                      ? <button className="text-left" onClick={() => setOpen({ card: c.id, sid: r.startup_id })}>
                        <Verdict cell={r.cells[c.id]} /> <span className="link text-xs">see proof</span></button>
                      : <span className="small">not checked</span>}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {general.length > 0 && (
        <>
          <h2 className="section-title mb-2 mt-8">Other findings</h2>
          <table className="table">
            <thead><tr><th>Startup</th><th>Finding</th><th>Source</th></tr></thead>
            <tbody>{general.map((f, i) => (
              <tr key={i}><td>{f.who.company_name}</td><td><Tag tone={f.status === 'manual' ? 'amber' : 'red'}>{f.agent}</Tag> {f.reason}{f.evidence_quote && <div className="small">"{f.evidence_quote}"</div>}</td>
                <td><Source pid={project.id} sid={f.who.startup_id} file={f.evidence_file} /></td></tr>))}</tbody>
          </table>
        </>
      )}

      {cell && (
        <div className="fixed inset-0 z-30 flex justify-end bg-slate-900/30" onClick={() => setOpen(null)}>
          <aside className="h-full w-full max-w-lg overflow-y-auto border-l border-slate-300 bg-white p-6" onClick={(e) => e.stopPropagation()}>
            <div className="mb-4 flex items-start justify-between gap-3">
              <div><div className="section-title">{cell.r.company_name}</div><p className="small">{cell.card.text}</p></div>
              <button className="btn-plain" onClick={() => setOpen(null)}>Close</button>
            </div>
            <Findings pid={project.id} sid={cell.r.startup_id} inpass={inpass} list={cell.r.findings.filter((f) => f.card_id === cell.card.id)} />
          </aside>
        </div>
      )}
    </>
  )
}

function Findings({ pid, sid, list, title, inpass }) {
  return (
    <table className="table">
      <thead><tr>{title && <th>Requirement</th>}<th>Result</th><th>Source</th></tr></thead>
      <tbody>
        {list.map((f, i) => (
          <tr key={i}>
            {title && <td>{title(f.card_id)}</td>}
            <td><Verdict cell={f} /> {f.reason}
              {f.evidence_quote && <div className="small mt-1">"{f.evidence_quote}"</div>}
              <div className="small">{f.agent}{f.status === 'met' ? `, proof: ${LEVELS[f.evidence_level]}` : ''}</div>
              {f.patent_no && <InPass {...inpass} sid={sid} number={f.patent_no} />}</td>
            <td><Source pid={pid} sid={sid} file={f.evidence_file} /></td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function Detail({ pid, r, title, inpass, notes }) {
  const c = r.cost
  const sheet = r.documents.find((d) => d.startsWith('cost_sheet'))
  const order = { red_flag: 0, not_met: 1, manual: 2, unanswered: 3, met: 4 }
  return (
    <>
      <a className="link text-sm" href={`#/p/${pid}/results`}>Back to the evidence</a>
      <Heading title={r.company_name}>
        {r.label && `${r.label}. `}{r.rank ? `Rank ${r.rank}. ` : ''}{r.rejected ? 'Not eligible.' : 'Passes every must-have requirement.'} Score {r.score} of {r.max_points}.
      </Heading>
      <p className="mb-6 max-w-[68ch] whitespace-pre-line">{r.report}</p>

      <h2 className="section-title mb-2">Every check</h2>
      <Findings pid={pid} sid={r.startup_id} title={title} inpass={inpass} list={[...r.findings].sort((a, b) => order[a.status] - order[b.status])} />

      {notes?.length > 0 && <Investigation pid={pid} sid={r.startup_id} notes={notes} />}

      <h2 className="section-title mb-2 mt-8">3-year cost</h2>
      <p className="mb-2 text-sm">One-time {lakh(c.one_time_total)} + 3 x {lakh(c.running_total_per_year)} per year = <b>{lakh(c.tco_3yr)}</b>
        {c.budget ? `, ${c.within_budget ? 'within' : 'over'} the ${lakh(c.budget)} budget.` : '.'}
        {' '}Source: <Source pid={pid} sid={r.startup_id} file={sheet} /></p>
      <table className="table">
        <thead><tr><th>Item</th><th className="text-right">Qty</th><th className="text-right">Unit price</th><th className="text-right">Amount</th><th>Reference price</th></tr></thead>
        <tbody>
          {c.one_time.map((i) => {
            const ref = c.price_checks.find((p) => p.item === i.item)
            return (
              <tr key={i.item}><td>{i.item}</td><td className="text-right">{i.qty}</td><td className="text-right">{rupees(i.unit_price_inr)}</td>
                <td className="text-right">{rupees(i.amount_inr)}</td>
                <td>{ref ? <>{rupees(ref.ref_price_inr)} {ref.overpriced ? <Tag tone="red">{ref.ratio}x reference</Tag> : ''}</> : '-'}</td></tr>
            )
          })}
          {c.running_per_year.map((i) => <tr key={i.item}><td>{i.item} (per year)</td><td /><td /><td className="text-right">{rupees(i.amount_inr)}</td><td /></tr>)}
        </tbody>
      </table>

      <h2 className="section-title mb-2 mt-8">Documents</h2>
      <ul className="flex flex-wrap gap-x-4 text-sm">{[...r.documents, 'proposal.txt'].map((d) => <li key={d}><Source pid={pid} sid={r.startup_id} file={d} /></li>)}</ul>
    </>
  )
}


/* What the investigator agent found about the open checks. Notes only: they never change a score or a rank. */
const VERDICT = { supported: ['green', 'Documents back the claim'], contradicted: ['red', 'Documents contradict the claim'], unresolved: ['amber', 'Still open'] }

function Investigation({ pid, sid, notes }) {
  return (
    <>
      <h2 className="section-title mb-1 mt-8">Investigator notes</h2>
      <p className="small mb-2">An AI agent looked into the open checks with read-only tools. It only writes notes: the score and rank above do not change, and every quote was found in the named file.</p>
      <div className="grid gap-3">
        {notes.map((n, i) => (
          <div key={i} className="box p-3">
            <div className="flex flex-wrap items-center gap-2"><b>{n.requirement}</b><Tag tone={VERDICT[n.verdict][0]}>{VERDICT[n.verdict][1]}</Tag></div>
            <p className="mt-1 text-sm">{n.conclusion}</p>
            {n.citations.map((c, j) => <div key={j} className="small">"{c.line}" in <Source pid={pid} sid={sid} file={c.file} /></div>)}
            {n.ask_startup && <p className="mt-2 text-sm"><b>Suggested request to the startup:</b> {n.ask_startup}</p>}
            <details className="mt-2 text-sm">
              <summary className="cursor-pointer">How it checked ({n.tool_calls} tool {n.tool_calls === 1 ? 'call' : 'calls'})</summary>
              <ol className="mt-1 list-decimal pl-5">{n.steps.map((s, k) => <li key={k}><code>{s.tool}({Object.values(s.args).join(', ')})</code> {s.result}</li>)}</ol>
            </details>
          </div>
        ))}
      </div>
    </>
  )
}

/* The officer looks the patent up on InPASS and records what they saw. The app never fills in or reads that page. */
function InPass({ pid, sid, number, checks, reload }) {
  const saved = checks[`${sid}:${number}`]
  const [officer, setOfficer] = useState(saved?.officer || '')
  const [notes, setNotes] = useState(saved?.notes || '')
  const { busy, error, act } = useAction()
  const record = (result) => act(result, async () => {
    await api(`/api/problems/${pid}/patent-checks/${sid}`, { number, result, officer, notes }, 'PUT')
    reload()
  })
  return (
    <div className="box mt-3 p-3">
      <div className="small">Demo copy of public records, not a live InPASS lookup.</div>
      <div className="my-2 flex flex-wrap items-center gap-2">
        <a className="btn-plain" href="https://iprsearch.ipindia.gov.in/publicsearch" target="_blank" rel="noreferrer">Check on InPASS</a>
        <code className="text-sm">{number}</code>
        <button className="link text-sm" onClick={() => navigator.clipboard.writeText(number)}>Copy</button>
      </div>
      <div className="mb-2 text-sm">{saved
        ? <><Tag tone={saved.result === 'matches' ? 'green' : 'red'}>{saved.result === 'matches' ? 'Matches' : "Doesn't match"}</Tag> {saved.officer}, {day(saved.checked_at)}</>
        : <Tag tone="amber">Waiting for officer check</Tag>}</div>
      <input aria-label="Your name" className="field mb-2" maxLength={80} placeholder="Your name" value={officer} onChange={(e) => setOfficer(e.target.value)} />
      <textarea aria-label="Notes" className="field mb-2 h-16" maxLength={1000} placeholder="Notes" value={notes} onChange={(e) => setNotes(e.target.value)} />
      <div className="flex gap-2">
        <button className="btn-plain" disabled={!!busy || officer.trim().length < 2} onClick={() => record('matches')}>Matches</button>
        <button className="btn-plain" disabled={!!busy || officer.trim().length < 2} onClick={() => record('does_not_match')}>Doesn&apos;t match</button>
      </div>
      {error && <Alert>{error}</Alert>}
    </div>
  )
}
