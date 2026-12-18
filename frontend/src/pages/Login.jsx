import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { go } from '../App.jsx'
import { HOME, SIDE, forgetNext, peekNext, signIn } from '../session.js'
import { Alert, Loading } from '../ui.jsx'

/* No form: choosing Government or Startup goes straight to that portal. Behind the scenes the prototype signs in
   with its sample officer or sample company, so the server still knows which side you are on. */
export default function Login({ role }) {
  const [error, setError] = useState('')
  useEffect(() => {
    if (!SIDE[role]) return
    let live = true
    ;(async () => {
      try {
        const samples = await api('/api/auth/samples')
        const who = role === 'government' ? samples.government : { username: samples.startup?.companies?.find((c) => c.username === 'tr1')?.username || samples.startup?.companies?.[0]?.username, password: samples.startup?.password }
        if (!who?.username) throw new Error('The sample logins are switched off on the backend (SAMPLE_LOGINS=0).')
        const session = await api('/api/auth/login', { role, username: who.username, password: who.password })
        if (!live) return
        signIn(session)
        const next = peekNext(role)
        forgetNext()
        go(next || HOME[role])
      } catch (e) { if (live) setError(e.message) }
    })()
    return () => { live = false }
  }, [role])

  if (!SIDE[role]) {
    return (
      <div className="grid max-w-3xl gap-6 sm:grid-cols-2">
        {Object.keys(SIDE).map((r) => <a key={r} href={`#/login/${r}`} className="btn w-fit">Enter as {SIDE[r].toLowerCase()}</a>)}
      </div>
    )
  }
  return error ? <Alert>{error}</Alert> : <Loading />
}

export function Signup() {
  go('#/login/startup')
  return null
}
