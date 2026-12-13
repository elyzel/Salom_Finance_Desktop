import { useState, type KeyboardEvent } from 'react'
import { Monitor, Moon, Sun } from 'lucide-react'
import type { ThemeMode } from '@/lib/theme'

const options: { value: ThemeMode; label: string; Icon: typeof Sun }[] = [
  { value: 'light', label: 'Claro', Icon: Sun },
  { value: 'dark', label: 'Escuro', Icon: Moon },
  { value: 'system', label: 'Sistema', Icon: Monitor },
]

export function ThemePicker({ value, onChange, compact = false }: {
  value: ThemeMode
  onChange: (mode: ThemeMode) => Promise<void> | void
  compact?: boolean
}) {
  const [open, setOpen] = useState(false)
  const selected = options.find((option) => option.value === value) || options[2]
  const SelectedIcon = selected.Icon

  function handleKeys(event: KeyboardEvent<HTMLDetailsElement>) {
    if (event.key === 'Escape') {
      setOpen(false)
      event.currentTarget.open = false
      event.currentTarget.querySelector('summary')?.focus()
    }
  }

  return <details className={`theme-picker ${compact ? 'theme-picker-compact' : ''}`} open={open} onToggle={(event) => setOpen(event.currentTarget.open)} onKeyDown={handleKeys}>
    <summary aria-haspopup="menu" aria-expanded={open} aria-label={`Tema atual: ${selected.label}. Alterar tema`} title={`Tema: ${selected.label}`}>
      <SelectedIcon size={17} aria-hidden="true" />
      {!compact && <span>Tema</span>}
      <span className="theme-picker-current">{selected.label}</span>
    </summary>
    <div className="theme-picker-menu" role="menu" aria-label="Escolher tema">
      {options.map(({ value: option, label, Icon }) => <button key={option} type="button" role="menuitemradio" aria-checked={option === value} className={option === value ? 'selected' : ''} onClick={() => { void onChange(option); setOpen(false) }}>
        <Icon size={16} aria-hidden="true" /><span>{label}</span>{option === value && <span className="theme-check" aria-hidden="true">✓</span>}
      </button>)}
    </div>
  </details>
}
