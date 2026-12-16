import { Alert, Heading, Tag, useApi } from '../ui.jsx'

export default function AnswerKey() {
  const { data, error } = useApi('/api/answer-key')
  if (error) return <Alert>{error}</Alert>
  if (!data) return <p className="small"><span className="spinner" /> Running the checks on the 5 sample problems...</p>
  return (
    <>
      <Heading title="Answer key">
        The sample data has 20 startups with known answers (demo_data/expected_results.csv). This page runs the checks and compares.
        {' '}{data.planted_caught} of {data.planted} planted problems caught; {data.caught - data.planted_caught} of {data.total - data.planted} clean startups ranked correctly.
      </Heading>
      <table className="table">
        <thead><tr><th>Startup</th><th>Expected</th><th>What should happen</th><th>What the checks found</th><th>Result</th></tr></thead>
        <tbody>
          {data.rows.map((row) => (
            <tr key={row.startup_id}>
              <td className="font-medium">{row.startup_id}</td>
              <td>{row.expected}</td>
              <td>{row.what_should_happen}</td>
              <td><ul className="list-disc pl-4">{row.agent_found.map((reason, i) => <li key={i}>{reason}</li>)}</ul></td>
              <td>{row.caught ? <Tag tone="green">Match</Tag> : <Tag tone="red">Missed</Tag>}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  )
}
