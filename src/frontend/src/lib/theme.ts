export type ThemeMode = 'light' | 'dark' | 'system'

const STORAGE_KEY = 'salom-theme-mode'
const USER_STORAGE_PREFIX = `${STORAGE_KEY}:user:`
const validModes: ThemeMode[] = ['light', 'dark', 'system']

function isThemeMode(value: string | null): value is ThemeMode {
  return value !== null && validModes.includes(value as ThemeMode)
}

export function readThemeMode(userId?: number): ThemeMode {
  try {
    const userValue = userId ? localStorage.getItem(`${USER_STORAGE_PREFIX}${userId}`) : null
    if (isThemeMode(userValue)) return userValue
    const value = localStorage.getItem(STORAGE_KEY)
    return isThemeMode(value) ? value : 'system'
  } catch {
    return 'system'
  }
}

export function writeThemeMode(mode: ThemeMode, userId?: number) {
  try {
    localStorage.setItem(STORAGE_KEY, mode)
    if (userId) localStorage.setItem(`${USER_STORAGE_PREFIX}${userId}`, mode)
  } catch {
    // The server preference remains authoritative if browser storage is unavailable.
  }
}

export function applyThemeMode(mode: ThemeMode) {
  const root = document.documentElement
  const media = window.matchMedia('(prefers-color-scheme: dark)')

  function applyResolvedTheme() {
    const resolved = mode === 'system' ? (media.matches ? 'dark' : 'light') : mode
    root.dataset.theme = resolved
    root.style.colorScheme = resolved
    const meta = document.querySelector<HTMLMetaElement>('meta[name="theme-color"]')
    if (meta) meta.content = getComputedStyle(root).getPropertyValue('--background').trim()
  }

  applyResolvedTheme()
  if (mode === 'system') media.addEventListener('change', applyResolvedTheme)
  return () => media.removeEventListener('change', applyResolvedTheme)
}
