import { useState } from 'react'
import { api } from '../api.js'
import { Alert, Heading, useAction, useApi } from '../ui.jsx'

const NAMES = {
  companies: 'Company register', dpiit: 'DPIIT recognition', gst: 'GST', patents: 'Patents', licences: 'Licences',
  labs: 'Accredited labs', blacklist: 'Blacklist', udyam: 'Udyam (MSME)', reference_prices: 'Reference prices',
}

export default function Records() {
  const tables = useApi('/api/records')
  const [tab, setTab] = useState('companies')
  const { busy, error, act } = useAction()
  const reset = () => act('reset', async () => { await api('/api/demo/reset', {}); tables.reload() })
  if (tables.error) return <Alert>{tables.error}</Alert>
  if (!tables.data) return <span className="spinner" />
  const table = tables.data.find((t) => t.name === tab)
  return (
    <>
      <Heading title="Government records" action={<button className="btn-plain" onClick={reset} disabled={!!busy}>Reload sample problems</button>}>
        The checks compare startup documents with these tables. A number that is not here gets "Not in our records: needs manual check".
        Edits are saved in the app database; demo_data is never changed.
      </Heading>
      {error && <Alert>{error}</Alert>}
      <div className="mb-4 flex flex-wrap gap-1 border-b border-slate-300" role="tablist">
        {tables.data.map((t) => (
          <button key={t.name} role="tab" aria-selected={tab === t.name} onClick={() => setTab(t.name)}
            className={`-mb-px border-b-2 px-3 py-1.5 text-sm ${tab === t.name ? 'border-navy-700 font-semibold text-navy-900' : 'border-transparent text-slate-600 hover:text-slate-900'}`}>
            {NAMES[t.name] || t.name} ({t.rows.length})
          </button>
        ))}
      </div>
      <Table key={tab} table={table} reload={tables.reload} />
    </>
  )
}

function Table({ table, reload }) {
  const blank = Object.fromEntries(table.columns.map((c) => [c, '']))
  const [editing, setEditing] = useState(null)
  const [draft, setDraft] = useState(blank)
  const { busy, error, act } = useAction()
  const save = () => act('save', async () => {
    await (editing === 'new' ? api(`/api/records/${table.name}`, draft) : api(`/api/records/${table.name}/${editing}`, draft, 'PUT'))
    setEditing(null); reload()
  })
  const remove = (id) => act('del', async () => { await api(`/api/records/${table.name}/${id}`, undefined, 'DELETE'); reload() })
  const edit = (row) => { setEditing(row._id); setDraft(Object.fromEntries(table.columns.map((c) => [c, row[c] ?? '']))) }
  const inputs = (
    <>
      {table.columns.map((c) => (
        <td key={c}><input aria-label={c} className="field min-w-[110px]" value={draft[c]} onChange={(e) => setDraft({ ...draft, [c]: e.target.value })} /></td>
      ))}
      <td className="whitespace-nowrap"><button className="btn" onClick={save} disabled={!!busy}>Save</button> <button className="btn-plain" onClick={() => setEditing(null)}>Cancel</button></td>
    </>
  )
  return (
    <>
      {error && <Alert>{error}</Alert>}
      <div className="mb-3"><button className="btn-plain" onClick={() => { setEditing('new'); setDraft(blank) }} disabled={editing === 'new'}>Add a row</button></div>
      <div className="overflow-x-auto">
        <table className="table">
          <thead><tr>{table.columns.map((c) => <th key={c}>{c.replaceAll('_', ' ')}</th>)}<th /></tr></thead>
          <tbody>
            {editing === 'new' && <tr>{inputs}</tr>}
            {table.rows.map((row) => (
              <tr key={row._id}>
                {editing === row._id ? inputs : (
                  <>
                    {table.columns.map((c) => <td key={c}>{row[c]}</td>)}
                    <td className="whitespace-nowrap"><button className="link text-sm" onClick={() => edit(row)}>Edit</button>{' '}
                      <button className="link text-sm text-red-800" onClick={() => remove(row._id)} disabled={!!busy}>Delete</button></td>
                  </>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}
