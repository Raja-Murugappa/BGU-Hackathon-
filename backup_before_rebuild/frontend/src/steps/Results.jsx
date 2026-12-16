import { useState } from 'react'
import { go } from '../App.jsx'
import { Alert, DocLink, Heading, LEVELS, NoRun, STATUS, Status, lakh, rupees, useApi } from '../ui.jsx'

export default function Results({ project, sid }) {
  const run = useApi(`/api/projects/${project.id}/run`)
  const [cell, setCell] = useState(null)
  if (!run.data) return <NoRun run={run} pid={project.id} />
  const { cards, results } = run.data
  const startup = results.find((r) => r.startup_id === sid)
  if (startup) return <Detail pid={project.id} r={startup} />

  const tiles = [
    ['Startups checked', results.length], ['Pass every gate', results.filter((r) => !r.rejected).length],
    ['Red flags raised', results.reduce((s, r) => s + r.red_flags.length, 0)],
    ['Claims verified', `${results.reduce((s, r) => s + r.verified_claims, 0)} of ${results.reduce((s, r) => s + r.claims, 0)}`],
  ]
  const general = results.flatMap((r) => r.red_flags.filter((f) => f.card_id === 'GENERAL').map((f) => ({ ...f, who: r })))
  const open = cell && { card: cards.find((c) => c.id === cell.card), r: results.find((r) => r.startup_id === cell.sid) }

  return (
    <>
      <Heading step={5} title="The evidence" action={<button className="btn" onClick={() => go(`#/p/${project.id}/decision`)}>Go to the decision →</button>}>
        Click a startup for every check, or any cell for the exact file and line behind it.
      </Heading>

      <div className="mb-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {tiles.map(([label, value]) => (
          <div key={label} className="panel !p-4"><div className="text-xs font-semibold text-slate-500">{label}</div><div className="text-3xl font-extrabold">{value}</div></div>
        ))}
      </div>

      <div className="panel mb-5">
        <h2 className="h2 mb-3">Ranking</h2>
        {results.map((r) => (
          <a key={r.startup_id} href={`#/p/${project.id}/results/${r.startup_id}`}
            className="grid items-center gap-3 border-b border-slate-100 py-3 last:border-0 hover:bg-slate-50 md:grid-cols-[40px_240px_1fr_150px]">
            <span className="text-2xl font-extrabold text-slate-300">{r.rank}</span>
            <div>
              <div className="font-bold">{r.company_name}</div>
              <span className={`chip border ${r.rejected ? STATUS.red_flag.colour : STATUS.met.colour}`}>{r.rejected ? '✕ Rejected at a gate' : '✓ Passes all gates'}</span>
            </div>
            <div>
              <div className="h-2.5 rounded-full bg-slate-100"><div className="h-full rounded-full bg-indigo-600" style={{ width: `${r.max_points ? (r.score / r.max_points) * 100 : 0}%` }} /></div>
              <div className="mt-1 text-xs text-slate-500">{r.rejected ? r.gate_failures[0].reason.split(' | ')[0] : r.report.split('\n')[0]}</div>
            </div>
            <div className="text-right"><span className="text-xl font-extrabold">{r.score}</span><span className="text-xs text-slate-500"> / {r.max_points}</span>
              <div className="text-xs text-slate-500">trust {Math.round(r.trust_score * 100)}% · {r.red_flags.length} flag(s)</div></div>
          </a>
        ))}
      </div>

      <div className="panel overflow-x-auto !p-0">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-slate-200">
              <th className="p-3 text-left text-xs uppercase text-slate-500">Compliance matrix</th>
              {results.map((r) => <th key={r.startup_id} className="min-w-[140px] p-3 text-left text-xs">{r.company_name.replace(' Pvt Ltd', '')}</th>)}
            </tr>
          </thead>
          <tbody>
            {cards.map((c) => (
              <tr key={c.id} className="border-b border-slate-100">
                <td className="max-w-xs p-3"><b className="font-mono text-xs">{c.id}</b> <span className="text-[10px] font-bold uppercase text-slate-400">{c.priority}</span><div>{c.text}</div></td>
                {results.map((r) => {
                  const value = r.cells[c.id]
                  if (!value) return <td key={r.startup_id} className="p-2 text-center text-slate-300">–</td>
                  return (
                    <td key={r.startup_id} className="p-2">
                      <button onClick={() => setCell({ card: c.id, sid: r.startup_id })} className={`w-full rounded-xl border p-2 text-left text-xs transition hover:shadow-md ${STATUS[value.status].colour}`}>
                        <div className="font-bold">{STATUS[value.status].icon} {STATUS[value.status].label}</div>
                        <div className="opacity-70">{LEVELS[value.evidence_level]}</div>
                      </button>
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {general.length > 0 && (
        <div className="mt-4"><Alert><b>Red flags not tied to one requirement</b>
          {general.map((f, i) => <p key={i}>⚑ {f.who.company_name}: {f.reason} <DocLink pid={project.id} sid={f.who.startup_id} file={f.evidence_file} /> <q className="italic">{f.evidence_quote}</q></p>)}
        </Alert></div>
      )}

      {open && (
        <div className="fixed inset-0 z-30 flex justify-end bg-slate-900/40" onClick={() => setCell(null)}>
          <div className="rise h-full w-full max-w-md overflow-y-auto bg-white p-5 shadow-2xl" onClick={(e) => e.stopPropagation()}>
            <button className="btn-soft float-right" onClick={() => setCell(null)}>Close</button>
            <h2 className="h2">{open.r.company_name}</h2>
            <p className="mb-4 text-sm text-slate-600">{open.card.id}: {open.card.text}</p>
            {open.r.cells[open.card.id].findings.map((f, i) => <Finding key={i} pid={project.id} sid={open.r.startup_id} f={f} />)}
          </div>
        </div>
      )}
    </>
  )
}

function Finding({ pid, sid, f }) {
  return (
    <div className={`mb-3 rounded-xl border p-3 text-sm ${STATUS[f.status].colour}`}>
      <div className="text-xs font-bold uppercase">{f.agent} · {LEVELS[f.evidence_level]}</div>
      <div className="my-1"><Status status={f.status} /></div>
      <p>{f.reason}</p>
      <p className="mt-1">📄 <DocLink pid={pid} sid={sid} file={f.evidence_file} /></p>
      {f.evidence_quote && <blockquote className="mt-1 border-l-4 border-current pl-2 italic">“{f.evidence_quote}”</blockquote>}
    </div>
  )
}

function Detail({ pid, r }) {
  const { cost } = r
  const lines = [...cost.one_time.map((i) => [i.item, `${i.qty} x ${rupees(i.unit_price_inr)}`, i.amount_inr]),
    ...cost.running_per_year.map((i) => [i.item, 'per year', i.amount_inr])]
  return (
    <>
      <a className="link text-sm" href={`#/p/${pid}/results`}>← Back to all startups</a>
      <Heading title={r.company_name}>Rank {r.rank} · score {r.score} of {r.max_points} · {r.verified_claims} of {r.claims} claims verified</Heading>
      <div className="mb-4"><Alert tone={r.rejected ? 'red' : 'blue'}><span className="whitespace-pre-line">{r.report}</span></Alert></div>
      <div className="grid gap-5 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <h2 className="h2 mb-2">Every check</h2>
          {r.findings.map((f, i) => (
            <div key={i} className="mb-1 flex gap-2"><span className="w-20 shrink-0 pt-3 font-mono text-xs font-bold">{f.card_id}</span><div className="flex-1"><Finding pid={pid} sid={r.startup_id} f={f} /></div></div>
          ))}
        </div>
        <div className="space-y-4">
          <div className="panel">
            <h2 className="h2 mb-2">3-year cost</h2>
            {lines.map(([item, note, amount]) => (
              <div key={item + note} className="flex justify-between gap-2 border-b border-slate-100 py-1 text-xs"><span>{item}<span className="block text-slate-400">{note}</span></span><b>{rupees(amount)}</b></div>
            ))}
            {!lines.length && <p className="text-sm text-slate-500">No cost sheet found.</p>}
            <p className="mt-2 text-xs text-slate-500">{rupees(cost.one_time_total)} once + 3 × {rupees(cost.running_total_per_year)}</p>
            <p className={`text-xl font-extrabold ${cost.within_budget ? 'text-emerald-700' : 'text-rose-700'}`}>{rupees(cost.tco_3yr)}</p>
            <p className="text-xs">Budget {lakh(cost.budget)}</p>
            {cost.price_checks.filter((c) => c.overpriced).map((c) => <p key={c.item} className="mt-1 text-xs font-bold text-rose-700">⚑ {c.item}: {c.ratio}× the reference price</p>)}
          </div>
          <div className="panel">
            <h2 className="h2 mb-2">Documents</h2>
            <ul className="space-y-1 text-sm">{r.documents.map((f) => <li key={f}>📄 <DocLink pid={pid} sid={r.startup_id} file={f} /></li>)}</ul>
            <h3 className="label mt-3">Proposal</h3>
            <p className="whitespace-pre-line text-xs text-slate-600">{r.proposal || 'None'}</p>
          </div>
        </div>
      </div>
    </>
  )
}
