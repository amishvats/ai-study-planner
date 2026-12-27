import { useSubjects } from '../api/hooks'
import type { PlanSummary } from '../api/types'
import { formatLongDate } from '../lib/time'

export function PlanResult({ result, onClose }: { result: PlanSummary; onClose: () => void }) {
  const subjects = useSubjects()
  const nameOf = (id: string | number) => subjects.data?.find((s) => s.id === Number(id))?.name ?? `Subject ${id}`
  const finishes = Object.entries(result.finish_dates)

  return (
    <section className="card stack result">
      <div className="row between">
        <h2>{result.sessions_created === 0 ? 'Nothing was scheduled' : 'Plan ready'}</h2>
        <button className="btn btn-ghost btn-sm" onClick={onClose} aria-label="Dismiss">✕</button>
      </div>

      {result.sessions_created > 0 && (
        <p>
          {result.sessions_created} study session{result.sessions_created === 1 ? '' : 's'} over <strong>{result.days_needed} day{result.days_needed === 1 ? '' : 's'}</strong>.
        </p>
      )}

      {result.warnings.map((w, i) => (
        <div key={i} className="alert alert-warn" role="alert">
          {w.message}
          {w.minutes_short > 0 && <strong> (about {(w.minutes_short / 60).toFixed(1)}h short)</strong>}
        </div>
      ))}

      {finishes.length > 0 && (
        <ul className="plain-list">
          {finishes.map(([id, date]) => (
            <li key={id} className="muted">
              <strong>{nameOf(id)}</strong>: {date ? `done by ${formatLongDate(date)}` : "doesn't fully fit"}
            </li>
          ))}
        </ul>
      )}

      {result.unscheduled_topics.length > 0 && (
        <details>
          <summary className="muted">{result.unscheduled_topics.length} topic{result.unscheduled_topics.length === 1 ? '' : 's'} not scheduled</summary>
          <ul>{result.unscheduled_topics.map((t) => <li key={t.id}>{t.title}</li>)}</ul>
        </details>
      )}
    </section>
  )
}
