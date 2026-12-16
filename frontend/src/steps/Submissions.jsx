import { Heading, Tag } from '../ui.jsx'

export default function Submissions({ project }) {
  const list = project.startups
  return (
    <>
      <Heading title="Applications"
        action={project.status === 'published' && <a className="btn-plain" href={`#/portal/${project.id}`}>Open the startup portal for this problem</a>}>
        Startups apply on the startup portal. Only submitted applications are checked.
        {project.status !== 'published' && ' This problem is not published, so startups cannot apply yet.'}
      </Heading>
      {list.length === 0 ? <p className="small">No applications yet.</p> : (
        <table className="table">
          <thead><tr><th>Company</th><th>Status</th><th>Required documents</th><th>CIN</th><th>DPIIT</th><th>GSTIN</th></tr></thead>
          <tbody>
            {list.map((s) => (
              <tr key={s.id}>
                <td><a className="link" href={`#/apply/${s.id}`}>{s.company_name}</a>{s.sample && <> <Tag>Sample</Tag></>}</td>
                <td>{s.submitted ? <Tag tone="green">Submitted</Tag> : <Tag>In progress</Tag>}</td>
                <td>{s.sample ? `${s.files} files (sample import)` : `${s.required_done} of ${s.required_total} uploaded`}</td>
                <td>{s.details.cin || '-'}</td><td>{s.details.dpiit_no || '-'}</td><td>{s.details.gstin || '-'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  )
}
