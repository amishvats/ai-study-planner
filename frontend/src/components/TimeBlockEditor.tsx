import { useState } from 'react'
import type { TimeBlock } from '../api/types'
import { DAY_NAMES, minutesOf, totalHours } from '../lib/time'

interface Props {
  blocks: TimeBlock[]
  onChange: (blocks: TimeBlock[]) => void
  defaultStart: string
  defaultEnd: string
  addLabel: string
}

const PRESETS: { label: string; days: number[] }[] = [
  { label: 'Mon–Fri', days: [0, 1, 2, 3, 4] },
  { label: 'Weekend', days: [5, 6] },
  { label: 'Every day', days: [0, 1, 2, 3, 4, 5, 6] },
]

/** Pick days, pick a time window, add it to all picked days at once. */
export function TimeBlockEditor({ blocks, onChange, defaultStart, defaultEnd, addLabel }: Props) {
  const [days, setDays] = useState<number[]>([])
  const [start, setStart] = useState(defaultStart)
  const [end, setEnd] = useState(defaultEnd)
  const [error, setError] = useState<string | null>(null)

  const toggle = (d: number) => setDays((cur) => (cur.includes(d) ? cur.filter((x) => x !== d) : [...cur, d]))

  function add() {
    if (days.length === 0) return setError('Pick at least one day.')
    if (minutesOf(end) <= minutesOf(start)) return setError('The end time must be after the start time.')
    for (const d of days) {
      const clash = blocks.some((b) => b.day === d && minutesOf(start) < minutesOf(b.end) && minutesOf(end) > minutesOf(b.start))
      if (clash) return setError(`${DAY_NAMES[d]} already has a window that overlaps this one.`)
    }
    setError(null)
    onChange([...blocks, ...days.map((day) => ({ day, start, end }))])
    setDays([])
  }

  const remove = (target: TimeBlock) =>
    onChange(blocks.filter((b) => !(b.day === target.day && b.start === target.start && b.end === target.end)))

  const hours = totalHours(blocks)
  return (
    <div className="stack">
      <div className="stack-sm">
        <div className="chips" role="group" aria-label="Days">
          {DAY_NAMES.map((name, d) => (
            <button key={name} type="button" className={days.includes(d) ? 'day-chip on' : 'day-chip'} aria-pressed={days.includes(d)} onClick={() => toggle(d)}>
              {name}
            </button>
          ))}
        </div>
        <div className="row wrap">
          <span className="muted">Quick pick:</span>
          {PRESETS.map((p) => (
            <button key={p.label} type="button" className="link-btn" onClick={() => setDays(p.days)}>{p.label}</button>
          ))}
        </div>
        <div className="row wrap">
          <label className="inline-field">From <input type="time" value={start} onChange={(e) => setStart(e.target.value)} /></label>
          <label className="inline-field">to <input type="time" value={end} onChange={(e) => setEnd(e.target.value)} /></label>
          <button type="button" className="btn" onClick={add}>{addLabel}</button>
        </div>
        {error && <div className="alert" role="alert">{error}</div>}
      </div>

      {blocks.length === 0 ? (
        <p className="muted">Nothing added yet.</p>
      ) : (
        <div className="stack-sm">
          {DAY_NAMES.map((name, d) => {
            const dayBlocks = blocks.filter((b) => b.day === d).sort((a, b) => minutesOf(a.start) - minutesOf(b.start))
            if (dayBlocks.length === 0) return null
            return (
              <div key={name} className="block-row">
                <strong className="day-label">{name}</strong>
                <div className="row wrap">
                  {dayBlocks.map((b) => (
                    <span key={b.start + b.end} className="pill">
                      {b.start}–{b.end}
                      <button type="button" className="pill-x" aria-label={`Remove ${name} ${b.start} to ${b.end}`} onClick={() => remove(b)}>×</button>
                    </span>
                  ))}
                </div>
              </div>
            )
          })}
          <p className="muted">≈ {hours.toFixed(hours % 1 ? 1 : 0)} hours per week</p>
        </div>
      )}
    </div>
  )
}
