import { api } from '../api.js'
import { Alert, DOMAINS, Heading, Tag, useAction, useApi } from '../ui.jsx'

const STATUS = { draft: ['Draft, not open to startups', 'grey'], published: ['Published', 'green'] }

export default function Problems() {
  const list = useApi('/api/problems')
  const { busy, error, act } = useAction()
  const remove = (p) => window.confirm(`Delete "${p.title}" and all its applications?`) &&
    act(p.id, async () => { await api(`/api/problems/${p.id}`, undefined, 'DELETE'); list.reload() })

  return (
    <>
      <Heading title="Problems" action={<a className="btn" href="#/new">Post a new problem</a>}>
        Each problem becomes requirement cards and a list of documents that startups must upload.
        Submitted documents are checked against records and the cards, and the officer makes the final choice.
      </Heading>
      {(error || list.error) && <Alert>{error || list.error}</Alert>}
      {list.data && <Counts list={list.data} />}
      {!list.data ? <p className="small"><span className="spinner" /> Loading...</p> : (
        <table className="table">
          <thead><tr><th>Problem</th><th>Domain</th><th>Status</th><th>Applications</th><th>Deadline</th><th /></tr></thead>
          <tbody>
            {list.data.map((p) => (
              <tr key={p.id}>
                <td><a className="link font-medium" href={`#/p/${p.id}/requirements`}>{p.title}</a>
                  <div className="small">{p.department}</div></td>
                <td>{DOMAINS[p.domain] || p.domain}{p.sample && <> <Tag>Sample</Tag></>}</td>
                <td><Tag tone={STATUS[p.status][1]}>{STATUS[p.status][0]}</Tag></td>
                <td>{p.submitted} submitted{p.drafts ? `, ${p.drafts} in progress` : ''}</td>
                <td>{p.deadline || '-'}</td>
                <td className="text-right">{!p.sample && <button className="btn-plain" disabled={!!busy} onClick={() => remove(p)}>Delete</button>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  )
}

function Counts({ list }) {
  const sum = (key) => list.reduce((n, p) => n + (p[key] || 0), 0)
  const items = [
    ['Problems', list.length], ['Open to startups', list.filter((p) => p.status === 'published').length],
    ['Applications submitted', sum('submitted')], ['Applications in progress', sum('drafts')],
  ]
  return (
    <dl className="mb-6 grid grid-cols-2 gap-3 md:grid-cols-4">
      {items.map(([label, value]) => (
        <div key={label} className="card px-5 py-4">
          <span className="mb-2 block h-1 w-8 rounded-full bg-sun-400" />
          <dt className="small">{label}</dt>
          <dd className="text-2xl font-semibold text-deep-900">{value}</dd>
        </div>
      ))}
    </dl>
  )
}
