import { Alert, ChosenBy, CompanyBadges, Heading, Tag, companyStatus, useApi } from '../ui.jsx'
import { ProductCard } from './Catalogue.jsx'

export default function Company({ cid }) {
  const company = useApi(`/api/sellers/${cid}`)
  if (company.error) return <Alert>{company.error}</Alert>
  if (!company.data) return <span className="spinner" />
  const c = company.data
  const [status, tone] = companyStatus(c)
  const listed = c.debarred ? [] : c.products.filter((p) => p.status === 'listed')
  const numbers = c.fields.filter((f) => c.details[f.key])

  return (
    <>
      <a className="link text-sm" href="#/catalogue">Catalogue</a>
      <Heading title={c.company_name} action={<><Tag tone={tone}>{status}</Tag>{c.sample && <Tag>Sample company</Tag>}</>}>
        {c.about || 'No description given.'}
      </Heading>
      {c.debarred && <Alert>This company is on the debarment list: {c.debarred}. Its products are not shown in the catalogue.</Alert>}

      <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
        <aside className="space-y-4">
          <section className="card p-5">
            <h2 className="section-title mb-3">What the government records say</h2>
            <CompanyBadges badges={c.badges} reasons />
          </section>
          {numbers.length > 0 && (
            <section className="card p-5">
              <h2 className="section-title mb-3">Registration details</h2>
              <dl className="space-y-2 text-sm">
                {numbers.map((f) => (
                  <div key={f.key}><dt className="small">{f.label}</dt><dd className="font-medium">{c.details[f.key]}</dd></div>
                ))}
              </dl>
            </section>
          )}
        </aside>

        <div>
          {c.recognitions.length > 0 && (
            <section className="mb-8">
              <h2 className="section-title mb-3">Chosen by a government department</h2>
              <div className="space-y-2">
                {c.recognitions.map((r) => (
                  <ChosenBy key={r.problem_id} department={r.department} date={r.chosen_at}
                    problem={r.product_name ? `${r.product_name}, for ${r.problem_title}` : r.problem_title} />
                ))}
              </div>
            </section>
          )}
          <section>
            <h2 className="section-title mb-3">Products in the catalogue ({listed.length})</h2>
            {listed.length ? (
              <div className="grid gap-5 sm:grid-cols-2">{listed.map((p) => <ProductCard key={p.id} product={p} showCompany={false} />)}</div>
            ) : <p className="small">No product listed.</p>}
          </section>
        </div>
      </div>
    </>
  )
}
