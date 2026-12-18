import { DOMAINS, Heading, lakh } from '../ui.jsx'

export default function Problem({ project: p }) {
  const rows = [['Department', p.department], ['Domain', DOMAINS[p.domain]], ['Budget for 3 years', lakh(p.budget_inr_3yr)],
    ['Scale', p.scale || 'not given'], ['Patent', { required: 'Required', preferred: 'Preferred', not_needed: 'Not needed' }[p.patent_rule]],
    ['Deadline', p.deadline || 'not given'], ['Cards drafted by', { claude: 'Claude', groq: 'Groq', rules: 'built-in rules', sample: 'sample data' }[p.engine]]]
  return (
    <>
      <Heading title="Problem">What the department posted. To change the requirements, use the next tab.</Heading>
      <div className="grid gap-8 lg:grid-cols-[2fr_1fr]">
        <div>
          <h2 className="section-title mb-2">Problem statement</h2>
          <p className="max-w-[68ch] whitespace-pre-line">{p.text}</p>
          {p.questions?.length > 0 && (
            <>
              <h2 className="section-title mb-2 mt-6">Information still missing</h2>
              <ul className="list-disc pl-5">{p.questions.map((q) => <li key={q}>{q}</li>)}</ul>
            </>
          )}
        </div>
        <table className="table h-max">
          <tbody>{rows.map(([k, v]) => <tr key={k}><th className="w-40">{k}</th><td>{v}</td></tr>)}</tbody>
        </table>
      </div>
    </>
  )
}
