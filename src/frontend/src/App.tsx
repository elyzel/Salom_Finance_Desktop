import { useEffect, useState, type FormEvent } from 'react'
import { api, renewCsrf } from './lib/api'
import { AuthScreen } from './features/auth/AuthScreen'
import { Shell } from './features/shell/Shell'
import { applyThemeMode, readThemeMode, writeThemeMode, type ThemeMode } from './lib/theme'
import { ApiError } from './lib/api'
import { BrandLogo, LoadingScreen, OpeningSplash } from './components/BrandLogo'

type User = { id: number; email: string }
const OPENING_KEY = 'salom-opening-seen'

function shouldShowOpening(): boolean {
  const params = new URLSearchParams(window.location.search)
  const forceOpening = params.get('splash') === '1' || params.get('intro') === '1'
  try {
    return forceOpening || sessionStorage.getItem(OPENING_KEY) !== 'true'
  } catch {
    return true
  }
}

async function loadUserTheme(userId: number): Promise<ThemeMode> {
  try {
    const preference = await api<{ mode: ThemeMode }>('/api/preferences/theme')
    writeThemeMode(preference.mode, userId)
    return preference.mode
  } catch {
    return readThemeMode(userId)
  }
}

let adminLoginPromise: Promise<{ user: User }> | null = null
function openAdminSession() {
  if (!adminLoginPromise) {
    adminLoginPromise = api<{ user: User }>('/api/auth/admin', { method: 'POST', body: JSON.stringify({}) })
      .then(async (result) => { await renewCsrf(); return result })
      .finally(() => { adminLoginPromise = null })
  }
  return adminLoginPromise
}

export default function App() {
  const isAdminPath = window.location.pathname.replace(/\/+$/, '') === '/admin'
  const [user, setUser] = useState<User | null>(null)
  const [themeMode, setThemeMode] = useState<ThemeMode>(() => readThemeMode())
  const [checking, setChecking] = useState(true)
  const [opening] = useState(shouldShowOpening)
  const [openingTimeDone, setOpeningTimeDone] = useState(!opening)
  const [loadingVisible, setLoadingVisible] = useState(false)
  const [loadingError, setLoadingError] = useState('')
  const [retrySessionCheck, setRetrySessionCheck] = useState(0)
  const [authSubmitting, setAuthSubmitting] = useState(false)
  const [authError, setAuthError] = useState('')
  const [themeError, setThemeError] = useState('')
  const [registering, setRegistering] = useState(false)

  useEffect(() => applyThemeMode(themeMode), [themeMode])

  useEffect(() => {
    if (!opening) return
    const duration = window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 600 : 1100
    const timer = window.setTimeout(() => {
      try { sessionStorage.setItem(OPENING_KEY, 'true') } catch { /* Session storage is optional. */ }
      setOpeningTimeDone(true)
    }, duration)
    return () => window.clearTimeout(timer)
  }, [opening])

  useEffect(() => {
    if (!checking) { setLoadingVisible(false); return }
    const timer = window.setTimeout(() => setLoadingVisible(true), 300)
    return () => window.clearTimeout(timer)
  }, [checking, retrySessionCheck])

  useEffect(() => {
    let active = true
    setLoadingError('')
    async function openSpace() {
      try {
        const data = await api<{ user: User }>('/api/auth/me')
        if (active && (isAdminPath || data.user.email !== 'admin@salom.local')) {
          const preference = await loadUserTheme(data.user.id)
          if (active) { setThemeMode(preference); setUser(data.user) }
        }
      } catch (error) {
        if (isAdminPath) {
          try {
            const data = await openAdminSession()
            const preference = await loadUserTheme(data.user.id)
            if (active) { setThemeMode(preference); setUser(data.user) }
          } catch (error) {
            if (active) { setLoadingError(error instanceof Error ? error.message : 'Não foi possível abrir o acesso admin.') }
          }
        } else if (active && !(error instanceof ApiError && error.status === 401)) {
          setLoadingError(error instanceof Error ? error.message : 'Não foi possível carregar sua sessão.')
        }
      } finally {
        if (active) setChecking(false)
      }
    }
    void openSpace()
    return () => { active = false }
  }, [isAdminPath, retrySessionCheck])

  function retryLoading() {
    setLoadingError('')
    setLoadingVisible(false)
    setChecking(true)
    setRetrySessionCheck((value) => value + 1)
  }

  async function submitAuth(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setAuthError('')
    setAuthSubmitting(true)
    const form = new FormData(event.currentTarget)
    try {
      const result = await api<{ user: User }>(registering ? '/api/auth/register' : '/api/auth/login', {
        method: 'POST',
        body: JSON.stringify({ email: form.get('email'), password: form.get('password') }),
      })
      await renewCsrf()
      const preference = await loadUserTheme(result.user.id)
      setThemeMode(preference)
      setUser(result.user)
    } catch (error) {
      setAuthError(error instanceof Error ? error.message : 'Não foi possível entrar.')
    } finally {
      setAuthSubmitting(false)
    }
  }

  async function logout() {
    await api('/api/auth/logout', { method: 'POST' })
    setUser(null)
  }

  async function changeTheme(mode: ThemeMode) {
    setThemeMode(mode)
    setThemeError('')
    writeThemeMode(mode, user?.id)
    if (!user) return
    try {
      await api('/api/preferences/theme', { method: 'PUT', body: JSON.stringify({ mode }) })
    } catch (error) {
      setThemeError(error instanceof Error ? error.message : 'Não foi possível salvar a preferência de tema.')
    }
  }

  if (loadingError) return <main className="brand-splash" role="alert"><div className="brand-splash-content"><BrandLogo size={64} /><p className="brand-splash-error">{loadingError}</p><button className="secondary-button" onClick={retryLoading}>Tentar novamente</button></div></main>
  if (opening && (!openingTimeDone || checking)) return <OpeningSplash />
  if (checking) return loadingVisible ? <LoadingScreen /> : <div className="loading-screen loading-screen-pending" aria-hidden="true" />
  if (!user) return <AuthScreen registering={registering} setRegistering={setRegistering} onSubmit={submitAuth} error={authError} submitting={authSubmitting} />
  return <Shell user={user} onLogout={logout} themeMode={themeMode} onThemeChange={changeTheme} themeError={themeError} />
}
