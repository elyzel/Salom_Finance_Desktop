import { useEffect, useState, type FormEvent } from 'react'
import { api, renewCsrf } from './lib/api'
import { AuthScreen } from './features/auth/AuthScreen'
import { Shell } from './features/shell/Shell'

type User = { id: number; email: string }

export default function App() {
  const [user, setUser] = useState<User | null>(null)
  const [checking, setChecking] = useState(true)
  const [authError, setAuthError] = useState('')
  const [registering, setRegistering] = useState(false)

  useEffect(() => {
    api<{ user: User }>('/api/auth/me')
      .then((data) => setUser(data.user))
      .catch(() => undefined)
      .finally(() => setChecking(false))
  }, [])

  async function submitAuth(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setAuthError('')
    const form = new FormData(event.currentTarget)
    try {
      const result = await api<{ user: User }>(registering ? '/api/auth/register' : '/api/auth/login', {
        method: 'POST',
        body: JSON.stringify({ email: form.get('email'), password: form.get('password') }),
      })
      await renewCsrf()
      setUser(result.user)
    } catch (error) {
      setAuthError(error instanceof Error ? error.message : 'Não foi possível entrar.')
    }
  }

  async function logout() {
    await api('/api/auth/logout', { method: 'POST' })
    setUser(null)
  }

  if (checking) return <div className="loading-screen" role="status">Abrindo seu espaço financeiro…</div>
  if (!user) return <AuthScreen registering={registering} setRegistering={setRegistering} onSubmit={submitAuth} error={authError} />
  return <Shell user={user} onLogout={logout} />
}
