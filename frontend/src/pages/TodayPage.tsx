import { useState } from 'react'
import { Link } from 'react-router'
import { useAvailability, useRebalance, useReorderToday, useSessionsBetween, useSubjects, useToday } from '../api/hooks'
import type { PlanSummary } from '../api/types'
import { PlanControls } from '../components/PlanControls'
import { PlanResult } from '../components/PlanResult'
import { SessionCard } from '../components/SessionCard'
import { addDays, formatLongDate, todayLocal } from '../lib/time'

const RING = 2 * Math.PI * 27 // circumference of the progress ring

export function TodayPage() {
  const today = useToday()
  const subjects = useSubjects()
  const availability = useAvailability()
  const [todayStr] = useState(todayLocal)
  const missed = useSessionsBetween(addDays(todayStr, -14), addDays(todayStr, -1))
  const rebalance = useRebalance()
  const reorder = useReorderToday()
  const [result, setResult] = useState<PlanSummary | null>(null)

  if (today.isPending || subjects.isPending || availability.isPending) return <p className="muted">Loading…</p>
  if (today.error) return <div className="alert">{today.error.message}</div>

  const t = today.data
  const needsSetup = (subjects.data?.length ?? 0) === 0 || (availability.data?.availability.length ?? 0) === 0
  const missedCount = missed.data?.filter((s) => s.status === 'missed').length ?? 0
  // Only planned sessions can be moved. Done and skipped ones keep their time.
  const planned = t.sessions.filter((s) => s.status === 'planned')
  function moveSession(id: number, direction: -1 | 1) {
    const ids = planned.map((s) => s.id)
    const i = ids.indexOf(id)
    ;[ids[i], ids[i + direction]] = [ids[i + direction], ids[i]]
    reorder.mutate(ids)
  }
  const pct = t.total_today ? Math.round((t.done_today / t.total_today) * 100) : 0

  return (
    <div className="stack">
      <header className="today-hero">
        <div>
          <span className="eyebrow">Today</span>
          <h1>{formatLongDate(t.date)}</h1>
        </div>
        {t.total_today > 0 && (
          <div className="hero-stat" role="img" aria-label={`${t.done_today} of ${t.total_today} sessions done`}>
            <div className="ring">
              <svg viewBox="0 0 64 64" aria-hidden="true">
                <circle className="track" cx="32" cy="32" r="27" />
                <circle className="fill" cx="32" cy="32" r="27" strokeDasharray={RING} strokeDashoffset={RING * (1 - pct / 100)} />
              </svg>
              <div className="ring-text num-serif">{t.done_today}/{t.total_today}</div>
            </div>
            <div>
              <strong>{pct === 100 ? 'All done' : `${pct}% done`}</strong>
              <span className="muted">{t.total_today - t.done_today === 0 ? 'Nice work today' : `${t.total_today - t.done_today} to go`}</span>
            </div>
          </div>
        )}
      </header>

      {needsSetup && (
        <div className="card banner stack">
          <h2>Finish setting up first</h2>
          <p className="muted">We need your study hours and at least one subject with topics to build a plan.</p>
          <div><Link to="/setup" className="btn btn-primary">Go to setup</Link></div>
        </div>
      )}

      {missedCount > 0 && (
        <div className="mini-alert">
          <p>You have <strong>{missedCount} missed session{missedCount === 1 ? '' : 's'}</strong> from the last two weeks.</p>
          <button
            className="btn btn-primary btn-sm" disabled={rebalance.isPending}
            onClick={() => rebalance.mutate(undefined, { onSuccess: setResult })}
          >{rebalance.isPending ? 'Rebalancing…' : 'Fit them back in'}</button>
        </div>
      )}

      {result && <PlanResult result={result} onClose={() => setResult(null)} />}

      <div className="today-grid">
        <section className="stack" aria-label="Today's sessions">
          {t.total_today === 0 ? (
            <div className="card empty">
              <h3>Nothing planned for today</h3>
              <p className="muted">Make a plan with the panel {`on the side`}, or enjoy the day off.</p>
            </div>
          ) : (
            <>
              {reorder.error && <div className="alert" role="alert">{reorder.error.message}</div>}
              <ul className="timeline">
                {t.sessions.map((s) => {
                  const i = planned.findIndex((p) => p.id === s.id)
                  return (
                    <SessionCard
                      key={s.id} session={s}
                      onMove={i >= 0 && planned.length > 1 ? (d) => moveSession(s.id, d) : undefined}
                      canMoveUp={i > 0} canMoveDown={i >= 0 && i < planned.length - 1} moving={reorder.isPending}
                    />
                  )
                })}
              </ul>
            </>
          )}
          {t.total_today > 0 && t.done_today === t.total_today && <p className="all-done">All done for today. Nice work!</p>}
        </section>

        <aside className="today-aside">
          <PlanControls hasPlan={t.total_today > 0} onResult={setResult} />
        </aside>
      </div>
    </div>
  )
}
