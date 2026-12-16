import { Alert, Heading, useApi } from '../ui.jsx'

export default function AnswerKey() {
  const { data, error } = useApi('/api/answer-key')
  if (error) return <Alert>{error}</Alert>
  if (!data) return <span className="spinner" />
  return (
    <>
      <Heading title="Answer key">The agents’ findings on the 5 sample problems compared with demo_data/expected_results.csv.</Heading>
      <div className="mb-4 rounded-3xl bg-gradient-to-br from-indigo-900 to-slate-900 p-6 text-white">
        <div className="text-4xl font-extrabold">{data.caught} of {data.total} planted issues caught</div>
        <p className="text-sm text-indigo-200">{data.total} rows: {data.planted} with a planted problem ({data.planted_caught} caught) and {data.total - data.planted} clean ones that must rank first ({data.caught - data.planted_caught} correct).</p>
      </div>
      <div className="panel overflow-x-auto !p-0">
        <table className="w-full">
          <thead><tr>{['Startup', 'Expected', 'What should happen', 'What the agents found', 'Match'].map((h) => <th key={h} className="p-3 text-left text-xs uppercase text-slate-500">{h}</th>)}</tr></thead>
          <tbody>
            {data.rows.map((row) => (
              <tr key={row.startup_id} className="border-t border-slate-100 align-top text-xs">
                <td className="p-3 font-bold">{row.startup_id}</td>
                <td className="p-3 font-semibold">{row.expected}</td>
                <td className="p-3">{row.what_should_happen}</td>
                <td className="p-3">{row.agent_found.map((reason, i) => <div key={i}>• {reason}</div>)}</td>
                <td className="p-3 text-base">{row.caught ? '✅' : '❌'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}
