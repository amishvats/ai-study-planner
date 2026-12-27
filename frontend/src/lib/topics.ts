export const DIFFICULTY: Record<number, string> = { 1: 'Easy', 2: 'Medium', 3: 'Hard' }

export function formatMinutes(m: number): string {
  if (m < 60) return `${m} min`
  const h = Math.floor(m / 60)
  const rest = m % 60
  return rest ? `${h}h ${rest}m` : `${h}h`
}

/** "one topic per line" -> topic list. Blank lines are ignored; leading bullets and numbers are stripped. */
export function parseTopicLines(text: string): { title: string }[] {
  return text
    .split('\n')
    .map((line) => line.replace(/^\s*(?:[-*•]|\d+[.)])\s*/, '').trim())
    .filter(Boolean)
    .map((title) => ({ title: title.slice(0, 300) }))
}

/** A past-paper weight for display: at most 2 decimals, no trailing zeros (33.3333 -> "33.33", 12.50 -> "12.5"). */
export function formatWeight(w: number): string {
  return String(Number(w.toFixed(2)))
}
