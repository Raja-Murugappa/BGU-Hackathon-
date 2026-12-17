export const API = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'

/* api(path) reads; api(path, body) sends. body may be a FormData (file upload). */
export async function api(path, body, method) {
  const form = body instanceof FormData
  const options = { method: method || (body === undefined ? 'GET' : 'POST') }
  if (body !== undefined) {
    options.body = form ? body : JSON.stringify(body)
    if (!form) options.headers = { 'Content-Type': 'application/json' }
  }
  let response
  try {
    response = await fetch(API + path, options)
  } catch {
    throw new Error(`Cannot reach the backend at ${API}. Is it running?`)
  }
  if (!response.ok) {
    const { detail } = await response.json().catch(() => ({}))
    const message = Array.isArray(detail)
      ? detail.map((d) => `${d.loc?.slice(1).join(' ') || ''}: ${d.msg.replace('Value error, ', '')}`).join('. ') : detail
    throw new Error(message || `Request failed (${response.status})`)
  }
  return response.json()
}

export const docUrl = (pid, sid, file) => `${API}/api/problems/${pid}/documents/${sid}/${encodeURIComponent(file)}`
/* A company's or product's own file in the catalogue (photos, documents). */
export const fileUrl = (owner, file) => `${API}/api/catalogue/files/${owner}/${encodeURIComponent(file)}`
