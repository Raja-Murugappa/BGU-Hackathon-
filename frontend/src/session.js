import { useSyncExternalStore } from 'react'

/* Who is signed in. Kept in localStorage so a reload keeps the login, and shared between tabs. */
const KEY = 'startupbridge.session'
const NEXT = 'startupbridge.next'

function read() {
  try { return JSON.parse(localStorage.getItem(KEY)) } catch { return null }
}

let current = read()
const listeners = new Set()
const emit = () => listeners.forEach((f) => f())
/* A login or logout in another tab shows up here too. */
window.addEventListener('storage', (e) => { if (e.key === KEY) { current = read(); emit() } })

export const token = () => current?.token || ''
export const currentUser = () => current?.user || null
export const useUser = () => useSyncExternalStore((f) => { listeners.add(f); return () => listeners.delete(f) }, currentUser)

export function signIn(next) {
  current = next
  try { localStorage.setItem(KEY, JSON.stringify(next)) } catch { /* private mode: the login lasts until the page closes */ }
  emit()
}

export function signOut() {
  current = null
  try { localStorage.removeItem(KEY) } catch { /* nothing stored */ }
  emit()
}

/* The page a visitor tried to open before being sent to log in, so they land there afterwards. */
export const rememberNext = (hash, role) => sessionStorage.setItem(NEXT, JSON.stringify({ hash, role }))
export const peekNext = (role) => {
  try { const n = JSON.parse(sessionStorage.getItem(NEXT)); return n?.role === role ? n.hash : '' } catch { return '' }
}
export const forgetNext = () => sessionStorage.removeItem(NEXT)

export const HOME = { government: '#/government', startup: '#/startup' }
export const SIDE = { government: 'Government', startup: 'Startup' }
