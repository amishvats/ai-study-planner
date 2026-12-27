import { useState } from 'react'
import { Link } from 'react-router'
import { useSessionsBetween } from '../api/hooks'
import type { StudySessionItem } from '../api/types'
import { DAY_NAMES, addDays, hhmm, subjectColor, todayLocal } from '../lib/time'
import { formatMinutes } from '../lib/topics'

/** The Monday of the week containing `iso` (our weeks run Monday to Sunday). */
function mondayOf(iso: string): string {
  const [y, m, d] = iso.split('-').map(Number)
  const dayIndex = (new Date(y, m - 1, d).getDay() + 6) % 7 // JS: 0 = Sunday -> we want 0 = Monday
  return addDays(iso, -dayIndex)
}

function rangeLabel(from: string, to: string): string {
  const fmt = (iso: string) => {
    const [y, m, d] = iso.split('-').map(Number)
    return new Date(y, m - 1, d).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })
  }
  return `${fmt(from)} – ${fmt(to)}`
}

const STATUS_MARK: Record<string, string> = { done: '✓', skipped: '–', missed: '!' }

function WeekSession({ s }: { s: StudySessionItem }) {
  return (
    <li className={`week-session ${s.status}`} style={{ borderLeftColor: subjectColor(s.subject_id) }}
      title={`${s.subject_name} · ${s.topic_title} · ${s.status}`}>
      <div className="week-time">
        <span>{hhmm(s.start_time)}</span>
        <span className="week-dur">{formatMinutes(s.minutes)}</span>
        {STATUS_MARK[s.status] && <span className={`week-mark ${s.status}`} aria-label={s.status}>{STATUS_MARK[s.status]}</span>}
      </div>
      <div className="week-topic">{s.topic_title}</div>
    </li>
  )
}

export function WeekPage() {
  const [todayStr] = useState(todayLocal)
  const [offset, setOffset] = useState(0)
  const monday = addDays(mondayOf(todayStr), offset * 7)
  const sunday = addDays(monday, 6)
  const q = useSessionsBetween(monday, sunday)

  const days = DAY_NAMES.map((name, i) => {
    const date = addDays(monday, i)
    return { name, date, dayNum: Number(date.slice(8)), sessions: (q.data ?? []).filter((s) => s.date === date) }
  })
  const all = q.data ?? []
  const planned = all.reduce((n, s) => n + s.minutes, 0)
  const done = all.filter((s) => s.status === 'done').length

  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <span className="eyebrow">{offset === 0 ? 'This week' : offset > 0 ? 'Coming up' : 'Earlier'}</span>
          <h1>{rangeLabel(monday, sunday)}</h1>
        </div>
        <div className="row">
          <button className="btn" onClick={() => setOffset((o) => o - 1)} aria-label="Previous week">←</button>
          <button className="btn" disabled={offset === 0} onClick={() => setOffset(0)}>This week</button>
          <button className="btn" onClick={() => setOffset((o) => o + 1)} aria-label="Next week">→</button>
        </div>
      </div>

      {q.isPending && <p className="muted">Loading…</p>}
      {q.error && <div className="alert" role="alert">{q.error.message}</div>}

      {q.data && (
        <>
          <p className="muted">
            {all.length === 0
              ? 'Nothing planned this week.'
              : `${all.length} session${all.length === 1 ? '' : 's'} · ${formatMinutes(planned)} planned · ${done} done`}
            {all.length === 0 && <> <Link to="/">Generate a plan on the Today page.</Link></>}
          </p>
          <div className="week-grid">
            {days.map((d) => (
              <section key={d.date} className={d.date === todayStr ? 'week-day today' : 'week-day'} aria-label={`${d.name} ${d.dayNum}`}>
                <h3><span className="wd">{d.name}</span><span className="dn num-serif">{d.dayNum}</span></h3>
                {d.sessions.length === 0
                  ? <p className="muted week-free">Free</p>
                  : <ul className="plain-list">{d.sessions.map((s) => <WeekSession key={s.id} s={s} />)}</ul>}
              </section>
            ))}
          </div>
        </>
      )}
    </div>
  )
}
