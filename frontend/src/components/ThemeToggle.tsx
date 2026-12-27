import { useState } from 'react'
import { currentTheme, setTheme, type Theme } from '../lib/theme'
import { Icon } from './Icon'

export function ThemeToggle({ floating = false }: { floating?: boolean }) {
  const [theme, setLocal] = useState<Theme>(currentTheme)
  const next: Theme = theme === 'dark' ? 'light' : 'dark'

  return (
    <button
      type="button"
      className={floating ? 'btn btn-ghost icon-btn theme-float' : 'btn btn-ghost icon-btn'}
      aria-label={`Switch to ${next} mode`}
      title={`Switch to ${next} mode`}
      onClick={() => { setTheme(next); setLocal(next) }}
    >
      <Icon name={theme === 'dark' ? 'sun' : 'moon'} />
    </button>
  )
}
