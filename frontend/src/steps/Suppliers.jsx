import { Alert, Heading, Tag, rupees, useApi } from '../ui.jsx'

const TONE = { recommended: 'green', needs_check: 'amber', integrity_hold: 'red', not_eligible: 'red' }

/* Catalogue products that may fit this problem, each already put through the application checks. */
export default function Suppliers({ project }) {
  const found = useApi(`/api/problems/${project.id}/suppliers`)
  if (found.error) return <Alert>{found.error}</Alert>
  if (!found.data) return <p className="small"><span className="spinner" /> Searching the catalogue and checking the best matches...</p>
  const { suppliers, searched, note } = found.data

  return (
    <>
      <Heading title="Suggested suppliers">
        Products from the catalogue that match this problem's words and requirements, searched among {searched} listed
        products. Each one went through the same checks as an application. This is only a suggestion: nothing is
        sent to the suppliers. {note}
      </Heading>
      {suppliers.length === 0 ? <Alert tone="amber">No catalogue product matches this problem.</Alert> : (
        <table className="table">
          <thead>
            <tr><th>Product</th><th>Why it matched</th><th>Documents for the requirements</th><th>Checks</th><th>Listed price</th></tr>
          </thead>
          <tbody>
            {suppliers.map((s) => (
              <tr key={s.product_id}>
                <td>
                  <a className="link font-semibold" href={`#/product/${s.product_id}`}>{s.name}</a>
                  <div className="small"><a className="link" href={`#/company/${s.seller.id}`}>{s.seller.company_name}</a> · {s.category_label}</div>
                  {s.already_applied && <div className="mt-1"><Tag tone="deep">Already applied</Tag></div>}
                </td>
                <td className="small">
                  {s.same_category ? 'Same field. ' : ''}Matching words: {s.matched.slice(0, 6).join(', ') || 'none'}
                </td>
                <td className="small">
                  {s.coverage.covered} of {s.coverage.total} requirements have a document
                  {s.coverage.missing.length > 0 && (
                    <ul className="mt-1 list-disc pl-4">{s.coverage.missing.map((m) => <li key={m}>No document: {m}</li>)}</ul>
                  )}
                </td>
                <td>
                  <Tag tone={TONE[s.check.group]}>{s.check.group_label}</Tag>
                  <div className="small mt-1">Quality {s.check.quality.toFixed(1)}%</div>
                  {[...s.check.gate_failures, ...s.check.red_flags].slice(0, 2).map((r) => <div key={r} className="small mt-1 text-red-900">{r}</div>)}
                  {s.check.manual_checks.length > 0 && <div className="small mt-1">{s.check.manual_checks.length} item(s) for a person to check</div>}
                </td>
                <td className="small">
                  {rupees(s.unit_price_inr)} {s.unit}
                  {s.running_cost_per_year_inr > 0 && <div>+ {rupees(s.running_cost_per_year_inr)} a year</div>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  )
}
