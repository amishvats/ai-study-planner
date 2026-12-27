export type Theme = 'light' | 'dark'

const KEY = 'theme'

/** What the page is showing right now (index.html sets it before the first paint). */
export function currentTheme(): Theme {
  return document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light'
}

/** Show a theme and remember the choice on this device. */
export function setTheme(theme: Theme): void {
  document.documentElement.dataset.theme = theme
  try {
    localStorage.setItem(KEY, theme)
  } catch {
    // private mode / storage blocked: the theme still changes, it just won't be remembered
  }
}
