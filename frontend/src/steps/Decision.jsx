import { useState } from 'react'
import { api } from '../api.js'
import { Alert, Heading, NoRun, Source, Tag, count, lakh, useAction, useApi } from '../ui.jsx'

const GROUP_TONE = { recommended: 'green', needs_check: 'amber', integrity_hold: 'red', not_eligible: 'red' }
const PROMISE_BADGE = {
  proven: ['Proven', 'green'],
  weak_proof: ['Own doc', 'amber'],
  unproven: ['Unproven', 'red'],
  unbudgeted: ['Unbudgeted', 'red'],
  contradicted: ['Contradicted', 'red'],
}
const COST_LABEL = {
  covered: 'In cost sheet',
  bundled_unitemized: 'Bundled (confirm)',
  missing_budget: 'Missing Rs/yr',
  not_applicable: '–',
}

export default function Decision({ project, reload }) {
  const run = useApi(`/api/problems/${project.id}/run`)
  if (!run.data) return <NoRun run={run} pid={project.id} />
  return <Choose project={project} run={run.data} saved={() => { run.reload(); reload() }} />
}

function PromiseSummary({ audit }) {
  if (!audit) return <span className="small">–</span>
  if (!audit.total) return <span className="small">No promises found</span>
  const gaps = audit.counts.unproven + audit.counts.unbudgeted + audit.counts.contradicted
  return (
    <div className="flex flex-wrap gap-1">
      {audit.counts.proven > 0 && <Tag tone="green">{audit.counts.proven} proven</Tag>}
      {audit.counts.weak_proof > 0 && <Tag tone="amber">{audit.counts.weak_proof} own-doc</Tag>}
      {gaps > 0 && <Tag tone="red">{count(gaps, 'gap')}</Tag>}
    </div>
  )
}

function Choose({ project, run: { suggestion, results, choice, promises = {} }, saved }) {
  const [picked, setPicked] = useState(choice?.startup_id || suggestion?.startup_id || results[0]?.startup_id)
  const [note, setNote] = useState(choice?.note || '')
  const [openSid, setOpenSid] = useState(() => suggestion?.startup_id || Object.keys(promises)[0] || '')
  const { busy, error, act } = useAction()
  const save = () => act('save', async () => { await api(`/api/problems/${project.id}/choice`, { startup_id: picked, note }); saved() })
  const chosen = results.find((r) => r.startup_id === picked)
  const audited = results.filter((r) => !r.rejected && promises[r.startup_id])

  return (
    <>
      <Heading title="Decision">The checks suggest. The officer decides, and the choice is recorded with a note.</Heading>
      {suggestion ? (
        <div className="card mb-6 border-l-4 border-l-sun-400 bg-sun-50 px-5 py-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="text-sm font-semibold text-deep-900">Top suggested: {suggestion.company_name}</div>
            <div className="flex flex-wrap gap-1.5 text-xs">
              {suggestion.final != null && <Tag tone="deep">QCBS {suggestion.final}</Tag>}
              {suggestion.quality != null && <Tag tone={suggestion.strength === 'weak' ? 'amber' : 'green'}>Quality {suggestion.quality}%</Tag>}
              {suggestion.cost_score != null && <Tag tone="grey">Cost score {suggestion.cost_score}</Tag>}
              {suggestion.close_call && <Tag tone="amber">Close call (gap {suggestion.gap})</Tag>}
            </div>
          </div>
          <p className="mt-1 whitespace-pre-line text-sm">{suggestion.reason}</p>
          {suggestion.notes?.length > 0 && (
            <ul className="mt-2 list-disc pl-5 text-xs text-slate-800">{suggestion.notes.map((n) => <li key={n}>{n}</li>)}</ul>
          )}
          {suggestion.stability?.changes?.length > 0 && (
            <p className="mt-2 text-xs text-slate-700">Weight sensitivity: {suggestion.stability.changes[0]}</p>
          )}
        </div>
      ) : <Alert tone="amber">No startup passes every must-have requirement.</Alert>}

      {suggestion?.watch_out.length > 0 && (
        <>
          <h2 className="section-title mb-2">Points to note</h2>
          <ul className="mb-6 list-disc pl-5 text-sm">{suggestion.watch_out.map((w) => <li key={w}>{w}</li>)}</ul>
        </>
      )}

      <h2 className="section-title mb-2">Ranked shortlist &amp; final choice ({results.length} team{results.length === 1 ? '' : 's'})</h2>
      <div className="overflow-x-auto">
        <table className="table mb-4">
          <thead>
            <tr>
              <th className="w-10" /><th>Rank</th><th>Startup</th><th>Tier</th>
              <th className="text-right">QCBS</th><th className="text-right">Quality</th><th className="text-right">3-yr cost</th>
              <th>Promise vs. Proof</th>
            </tr>
          </thead>
          <tbody>
            {results.map((r) => (
              <tr key={r.startup_id} className="cursor-pointer" onClick={() => setPicked(r.startup_id)}>
                <td><input type="radio" name="pick" aria-label={r.company_name} checked={picked === r.startup_id} onChange={() => setPicked(r.startup_id)} /></td>
                <td className="tabular-nums">{r.rank ? `#${r.rank}` : '–'}</td>
                <td>
                  <a className="link font-medium" href={`#/p/${project.id}/results/${r.startup_id}`} onClick={(e) => e.stopPropagation()}>{r.company_name}</a>
                  {r.report && <div className="small max-w-[42ch]">{r.report.split('\n')[0]}</div>}
                </td>
                <td>
                  <Tag tone={GROUP_TONE[r.group] || 'grey'}>{r.group_label || (r.rejected ? 'Not eligible' : 'Recommended')}</Tag>
                  {r.manual_checks.length > 0 && <> <Tag tone="amber">{count(r.manual_checks.length, 'manual check')}</Tag></>}
                </td>
                <td className="text-right tabular-nums">{r.final ?? r.score}</td>
                <td className="text-right tabular-nums">{r.quality != null ? `${r.quality}%` : `${r.score}/${r.max_points}`}</td>
                <td className="whitespace-nowrap text-right tabular-nums">{lakh(r.cost?.tco_3yr)}</td>
                <td><PromiseSummary audit={promises[r.startup_id]} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {audited.length > 0 && (
        <section className="mb-8">
          <h2 className="section-title mb-1">Promise vs. Proof audit (top {audited.length} eligible team{audited.length === 1 ? '' : 's'})</h2>
          <p className="small mb-3">Claims extracted from each startup&apos;s proposal and cross-checked against uploaded PDFs and cost lines.</p>
          <div className="mb-3 flex flex-wrap gap-2">
            {audited.map((r) => (
              <button key={r.startup_id} type="button"
                className={openSid === r.startup_id ? 'btn !py-1.5 !text-xs' : 'btn-plain !py-1.5 !text-xs'}
                onClick={() => setOpenSid(r.startup_id)}>
                {r.rank ? `#${r.rank} ` : ''}{r.company_name}
              </button>
            ))}
          </div>
          {promises[openSid] && (
            <div className="card p-4">
              <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                <div className="font-semibold text-deep-900">{promises[openSid].company_name}</div>
                <div className="small">{promises[openSid].summary}</div>
              </div>
              {promises[openSid].items.length > 0 ? (
                <table className="table">
                  <thead><tr><th>Proposal promise</th><th>Verdict</th><th>Proof in PDF</th><th>Cost sheet</th></tr></thead>
                  <tbody>
                    {promises[openSid].items.map((it, idx) => {
                      const [label, tone] = PROMISE_BADGE[it.verdict] || ['Check', 'grey']
                      return (
                        <tr key={idx}>
                          <td>
                            <div className="font-medium">{it.claim}</div>
                            <div className="small">&ldquo;{it.proposal_quote}&rdquo;</div>
                          </td>
                          <td><Tag tone={tone}>{label}</Tag><div className="small mt-1">{it.reason}</div></td>
                          <td>
                            <Source pid={project.id} sid={openSid} file={it.evidence_file} />
                            {it.evidence_quote && <div className="small mt-1">&ldquo;{it.evidence_quote}&rdquo;</div>}
                          </td>
                          <td className="whitespace-nowrap text-sm">{COST_LABEL[it.cost_status] || it.cost_status}</td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              ) : <p className="small">No concrete verifiable promises found in proposal.txt.</p>}
            </div>
          )}
        </section>
      )}

      {chosen?.rejected && <Alert tone="amber">This startup failed a must-have requirement. Give the reason in the note.</Alert>}
      <label className="label" htmlFor="note">Note for the record</label>
      <textarea id="note" className="field mb-3 h-24 max-w-2xl" maxLength={1000} value={note} onChange={(e) => setNote(e.target.value)} />
      <div><button className="btn" onClick={save} disabled={!!busy || !picked}>Mark as final choice</button></div>
      {error && <div className="mt-3"><Alert>{error}</Alert></div>}
      {choice && <p className="mt-3 text-sm text-green-800">Recorded: {choice.company_name}, {choice.chosen_at.replace('T', ' ')}.</p>}
    </>
  )
}
