import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { go } from '../App.jsx'
import { Alert, Heading, Tag, count, useAction } from '../ui.jsx'

const CHECKS = [
  ['Intake agent', 'Links each requirement to the uploaded document and typed values; flags typed values not found in the document'],
  ['Record agent', 'Company, DPIIT, GST and blacklist records'],
  ['Spec and cost agent', '3-year cost, reference prices, battery maths, licences, audits, labs, measured values'],
  ['Patent agent', 'Patent owner, status and fit'],
  ['Skeptic agent', 'Names and dates across documents, hidden instructions, copied proposals'],
  ['Collusion check', 'Across applicants: shared PDF author, identical or scaled cost sheets, bids packed under the budget cap, reused test results. A manual check for the officer, never a rejection'],
  ['Investigator (optional)', 'An AI agent with read-only tools looks into manual checks and weak proof and writes notes with verified quotes. Never changes a score or rank'],
  ['Scoring', 'Must-have requirements are gates; points = weight x strength of proof'],
  ['Promise vs. Proof', 'Audits proposal promises against uploaded PDFs and the cost sheet across up to 7 eligible teams'],
  ['Report agent', 'A short reason from verified facts only'],
]

export default function Checks({ project, reload }) {
  const [run, setRun] = useState(null)
  const { busy, error, act } = useAction()
  const names = Object.fromEntries(project.startups.map((s) => [s.id, s.company_name]))
  const submitted = project.startups.filter((s) => s.submitted).length

  useEffect(() => { if (project.has_run) api(`/api/problems/${project.id}/run`).then(setRun).catch(() => {}) }, [project.id])
  const start = () => act('run', async () => { setRun(await api(`/api/problems/${project.id}/run`, {})); reload() })

  return (
    <>
      <Heading title="Run checks"
        action={<>
          <button className="btn" onClick={start} disabled={!!busy || project.status !== 'published' || !submitted}>
            {busy ? <><span className="spinner" /> Running checks...</> : run ? 'Run checks again' : 'Run checks'}</button>
          {run && <button className="btn-plain" onClick={() => go(`#/p/${project.id}/results`)}>See the evidence</button>}
        </>}>
        Checks {count(submitted, 'submitted application')} against the approved requirements.
      </Heading>
      {project.status !== 'published' && <Alert tone="amber">Approve and publish the requirements first.</Alert>}
      {error && <Alert>{error}</Alert>}
      <table className="table mb-8">
        <thead><tr><th className="w-48">Check</th><th>What it does</th></tr></thead>
        <tbody>{CHECKS.map(([name, does]) => <tr key={name}><td className="font-medium">{name}</td><td>{does}</td></tr>)}</tbody>
      </table>
      {run && (
        <>
          <h2 className="section-title mb-2">Log of the last run</h2>
          <table className="table">
            <thead><tr><th>Startup</th><th>Check</th><th>Result</th></tr></thead>
            <tbody>
              {run.log.map((s, i) => (
                <tr key={i}>
                  <td>{names[s.startup_id] || s.startup_id}</td><td>{s.agent}</td>
                  <td>{s.problems ? <Tag tone="red">{count(s.problems, 'problem')}</Tag> : <Tag tone="green">OK</Tag>} {s.message}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </>
  )
}
