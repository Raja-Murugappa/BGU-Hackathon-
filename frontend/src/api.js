import { signOut, token } from './session.js'

export const API = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'

const signedHeaders = () => (token() ? { Authorization: `Bearer ${token()}` } : {})

/* api(path) reads; api(path, body) sends. body may be a FormData (file upload). The login token goes with every call. */
export async function api(path, body, method) {
  const form = body instanceof FormData
  const options = { method: method || (body === undefined ? 'GET' : 'POST'), headers: signedHeaders() }
  if (body !== undefined) {
    options.body = form ? body : JSON.stringify(body)
    if (!form) options.headers['Content-Type'] = 'application/json'
  }
  let response
  try {
    response = await fetch(API + path, options)
  } catch {
    throw new Error(`Cannot reach the backend at ${API}. Is it running?`)
  }
  if (!response.ok) {
    /* An expired or unknown token: forget it, and the page sends the person back to log in. */
    if (response.status === 401 && token() && !path.startsWith('/api/auth/login')) signOut()
    const { detail } = await response.json().catch(() => ({}))
    const message = Array.isArray(detail)
      ? detail.map((d) => `${d.loc?.slice(1).join(' ') || ''}: ${d.msg.replace('Value error, ', '')}`).join('. ') : detail
    throw new Error(message || `Request failed (${response.status})`)
  }
  return response.json()
}

/* A submitted document. A plain link cannot carry the login, so the file is fetched with it and opened in a new tab. */
export async function openFile(url) {
  const tab = window.open('', '_blank')                 // opened first, so the browser does not block it
  try {
    const response = await fetch(url, { headers: signedHeaders() })
    if (!response.ok) {
      const { detail } = await response.json().catch(() => ({}))
      throw new Error(detail || `The file could not be opened (${response.status})`)
    }
    const address = URL.createObjectURL(await response.blob())
    if (tab) tab.location.href = address
    else window.location.href = address
  } catch (e) {
    tab?.close()
    window.alert(e.message)
  }
}

export const docUrl = (pid, sid, file) => `${API}/api/problems/${pid}/documents/${sid}/${encodeURIComponent(file)}`
/* A company's or product's own file in the catalogue (photos, documents). */
export const fileUrl = (owner, file) => `${API}/api/catalogue/files/${owner}/${encodeURIComponent(file)}`
