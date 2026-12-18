import { useState } from 'react'
import { go } from '../App.jsx'
import { Heading, LEVELS, NoRun, Source, Tag, Verdict, lakh, rupees, useApi } from '../ui.jsx'

const PRIORITY = { must: 'Must', should: 'Should', nice: 'Nice' }

export default function Results({ project, sid }) {
  const run = useApi(`/api/problems/${project.id}/run`)
  const [open, setOpen] = useState(null)
  if (!run.data) return <NoRun run={run} pid={project.id} />
  const { cards, results } = run.data
  const title = (id) => (id === 'GENERAL' ? 'General' : cards.find((c) => c.id === id)?.text || id)
  const startup = results.find((r) => r.startup_id === sid)
  if (startup) return <Detail pid={project.id} r={startup} title={title} />

  const passed = results.filter((r) => !r.rejected).length
  const flags = results.reduce((s, r) => s + r.red_flags.length, 0)
  const manual = results.reduce((s, r) => s + r.manual_checks.length, 0)
  const verified = results.reduce((s, r) => s + r.verified_claims, 0)
  const claims = results.reduce((s, r) => s + r.claims, 0)
  const general = results.flatMap((r) => r.red_flags.filter((f) => f.card_id === 'GENERAL').map((f) => ({ ...f, who: r })))
  const cell = open && { card: cards.find((c) => c.id === open.card), r: results.find((r) => r.startup_id === open.sid) }

  return (
    <>
      <Heading title="Evidence" action={<button className="btn" onClick={() => go(`#/p/${project.id}/decision`)}>Go to the decision</button>}>
        {passed} of {results.length} startups passed every must-have requirement. {flags} red flag(s), {manual} item(s) need a manual check,
        {' '}{verified} of {claims} claims checked against records or independent documents.
      </Heading>

      <h2 className="section-title mb-2">Shortlist</h2>
      <table className="table mb-8">
        <thead><tr><th>Rank</th><th>Startup</th><th>Result</th><th className="text-right">Score</th><th>Red flags</th><th>Manual checks</th></tr></thead>
        <tbody>
          {results.map((r) => (
            <tr key={r.startup_id}>
              <td>{r.rank ?? '–'}</td>
              <td><a className="link font-medium" href={`#/p/${project.id}/results/${r.startup_id}`}>{r.company_name}</a></td>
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
                        <Verdict cell={r.cells[c.id]} /> <span className="link text-xs">details</span></button>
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
              <tr key={i}><td>{f.who.company_name}</td><td>{f.reason}{f.evidence_quote && <div className="small">"{f.evidence_quote}"</div>}</td>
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
            <Findings pid={project.id} sid={cell.r.startup_id} list={cell.r.findings.filter((f) => f.card_id === cell.card.id)} />
          </aside>
        </div>
      )}
    </>
  )
}

function Findings({ pid, sid, list, title }) {
  return (
    <table className="table">
      <thead><tr>{title && <th>Requirement</th>}<th>Result</th><th>Source</th></tr></thead>
      <tbody>
        {list.map((f, i) => (
          <tr key={i}>
            {title && <td>{title(f.card_id)}</td>}
            <td><Verdict cell={f} /> {f.reason}
              {f.evidence_quote && <div className="small mt-1">"{f.evidence_quote}"</div>}
              <div className="small">{f.agent}{f.status === 'met' ? `, proof: ${LEVELS[f.evidence_level]}` : ''}</div></td>
            <td><Source pid={pid} sid={sid} file={f.evidence_file} /></td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function Detail({ pid, r, title }) {
  const c = r.cost
  const sheet = r.documents.find((d) => d.startsWith('cost_sheet'))
  const order = { red_flag: 0, not_met: 1, manual: 2, unanswered: 3, met: 4 }
  return (
    <>
      <a className="link text-sm" href={`#/p/${pid}/results`}>Back to the evidence</a>
      <Heading title={r.company_name}>
        {r.rank ? `Rank ${r.rank}. ` : ''}{r.rejected ? 'Not eligible.' : 'Passes every must-have requirement.'} Score {r.score} of {r.max_points}.
      </Heading>
      <p className="mb-6 whitespace-pre-line">{r.report}</p>

      <h2 className="section-title mb-2">Every check</h2>
      <Findings pid={pid} sid={r.startup_id} title={title} list={[...r.findings].sort((a, b) => order[a.status] - order[b.status])} />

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

