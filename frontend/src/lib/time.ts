import type { TimeBlock } from '../api/types'

export const DAY_NAMES = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

/** "18:00:00" -> "18:00" (the backend sends seconds; time inputs and the UI don't want them). */
export const hhmm = (t: string): string => t.slice(0, 5)

export const normalizeBlocks = (blocks: TimeBlock[]): TimeBlock[] =>
  blocks.map((b) => ({ day: b.day, start: hhmm(b.start), end: hhmm(b.end) }))

export function minutesOf(t: string): number {
  const [h, m] = t.split(':').map(Number)
  return h * 60 + m
}

export const totalHours = (blocks: TimeBlock[]): number =>
  blocks.reduce((sum, b) => sum + (minutesOf(b.end) - minutesOf(b.start)), 0) / 60

/** Each subject keeps the same colour everywhere, derived from its id. */
export const subjectColor = (id: number): string => `var(--subject-${((id - 1) % 6) + 1})`

/** Today's date as YYYY-MM-DD in the browser's own timezone (toISOString() would give the UTC date). */
export function todayLocal(): string {
  const d = new Date()
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

/** "2027-01-04" + 7 -> "2027-01-11" (local calendar maths, so no timezone surprises). */
export function addDays(iso: string, days: number): string {
  const [y, m, d] = iso.split('-').map(Number)
  const date = new Date(y, m - 1, d + days)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

export function formatLongDate(iso: string): string {
  const [y, m, d] = iso.split('-').map(Number)
  return new Date(y, m - 1, d).toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long' })
}

/** Whole days from today until a YYYY-MM-DD date (negative if it has passed). */
export function daysUntil(iso: string, from: string = todayLocal()): number {
  const [y1, m1, d1] = from.split('-').map(Number)
  const [y2, m2, d2] = iso.split('-').map(Number)
  return Math.round((Date.UTC(y2, m2 - 1, d2) - Date.UTC(y1, m1 - 1, d1)) / 86_400_000)
}

/** "in 12 days", "tomorrow", "today", "3 days ago". */
export function countdown(iso: string): string {
  const n = daysUntil(iso)
  if (n === 0) return 'today'
  if (n === 1) return 'tomorrow'
  if (n === -1) return 'yesterday'
  return n > 0 ? `in ${n} days` : `${-n} days ago`
}

/** "2027-02-10" -> "10 Feb 2027" */
export function formatShortDate(iso: string): string {
  const [y, m, d] = iso.split('-').map(Number)
  return new Date(y, m - 1, d).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
}
