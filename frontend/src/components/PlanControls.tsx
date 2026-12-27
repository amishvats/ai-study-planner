import { useState } from 'react'
import { useCrashPreview, useGeneratePlan, useRebalance } from '../api/hooks'
import type { CrashLimit, Mode, PlanSummary } from '../api/types'
import { addDays, todayLocal } from '../lib/time'
import { formatMinutes } from '../lib/topics'
import { useDebounced } from '../lib/useDebounced'

const PRESETS = [
  { label: '1 week', days: 7 },
  { label: '2 weeks', days: 14 },
  { label: '1 month', days: 30 },
]

const TIME_PRESETS: { label: string; limit: CrashLimit }[] = [
  { label: '2 hours', limit: { unit: 'hours', amount: 2 } },
  { label: '6 hours', limit: { unit: 'hours', amount: 6 } },
  { label: '1 day', limit: { unit: 'days', amount: 1 } },
  { label: '2 days', limit: { unit: 'days', amount: 2 } },
  { label: '1 week', limit: { unit: 'days', amount: 7 } },
]
const MAX_AMOUNT = { hours: 72, days: 30 }

export function PlanControls({ hasPlan, onResult }: { hasPlan: boolean; onResult: (r: PlanSummary) => void }) {
  const generate = useGeneratePlan()
  const rebalance = useRebalance()
  const [today] = useState(todayLocal)
  const [mode, setMode] = useState<Mode>('normal')
  const [studyUntil, setStudyUntil] = useState('')
  const [coverage, setCoverage] = useState(70)
  const debouncedCoverage = useDebounced(coverage)
  // Crash mode can pick topics by "% of marks" or by the real time the student has left.
  const [crashBy, setCrashBy] = useState<'marks' | 'time'>('marks')
  const [unit, setUnit] = useState<CrashLimit['unit']>('hours')
  const [amountText, setAmountText] = useState('2')
  const parsed = Number.parseInt(amountText, 10)
  const amount = Number.isInteger(parsed) && parsed >= 1 && parsed <= MAX_AMOUNT[unit] ? parsed : null
  const limit: CrashLimit | null = crashBy === 'time' && amount !== null ? { unit, amount } : null
  // Debounce the plain values: an object is rebuilt on every render, so it would never look "unchanged".
  const dUnit = useDebounced(limit ? limit.unit : null)
  const dAmount = useDebounced(limit ? limit.amount : null)
  const debouncedLimit: CrashLimit | null = dUnit && dAmount ? { unit: dUnit, amount: dAmount } : null
  const preview = useCrashPreview(debouncedCoverage, debouncedLimit, mode === 'crash')
  const badTime = mode === 'crash' && crashBy === 'time' && amount === null

  const pending = generate.isPending || rebalance.isPending
  const error = generate.error ?? rebalance.error

  function run() {
    rebalance.reset()
    generate.mutate(
      mode === 'normal'
        ? { mode, study_until: studyUntil || null }
        : limit
          ? { mode, crash_limit_unit: limit.unit, crash_limit_amount: limit.amount }
          : { mode, coverage_percent: coverage },
      { onSuccess: onResult },
    )
  }

  function runRebalance() {
    generate.reset()
    rebalance.mutate(undefined, { onSuccess: onResult })
  }

  const selected = preview.data?.topics.filter((t) => t.selected) ?? []
  return (
    <section className="card stack">
      <div className="row between wrap">
        <h2>Make a plan</h2>
        <div className="tabs seg" role="tablist" aria-label="Study mode">
          <button type="button" role="tab" aria-selected={mode === 'normal'} className={mode === 'normal' ? 'tab active' : 'tab'} onClick={() => setMode('normal')}>Normal</button>
          <button type="button" role="tab" aria-selected={mode === 'crash'} className={mode === 'crash' ? 'tab active' : 'tab'} onClick={() => setMode('crash')}>Crash</button>
        </div>
      </div>

      {mode === 'normal' ? (
        <div className="stack-sm">
          <p className="muted">Spread every topic over your free time, giving more time to subjects with more credits.</p>
          <div className="row wrap">
            <label className="inline-field">
              Finish by
              <input type="date" value={studyUntil} min={today} onChange={(e) => setStudyUntil(e.target.value)} />
            </label>
            {PRESETS.map((p) => (
              <button key={p.label} type="button" className="link-btn" onClick={() => setStudyUntil(addDays(today, p.days))}>{p.label}</button>
            ))}
            {studyUntil && <button type="button" className="link-btn muted" onClick={() => setStudyUntil('')}>Clear</button>}
          </div>
          <small className="muted">{studyUntil ? 'Subjects with an earlier exam date will finish before their exam.' : 'No date? We plan the next 4 weeks.'}</small>
        </div>
      ) : (
        <div className="stack-sm">
          <p className="muted">Short on time? Study only the topics that show up most in past papers, most important first.</p>
          <div className="tabs seg" role="tablist" aria-label="How to pick topics">
            <button type="button" role="tab" aria-selected={crashBy === 'marks'} className={crashBy === 'marks' ? 'tab active' : 'tab'} onClick={() => setCrashBy('marks')}>By marks covered</button>
            <button type="button" role="tab" aria-selected={crashBy === 'time'} className={crashBy === 'time' ? 'tab active' : 'tab'} onClick={() => setCrashBy('time')}>By time I have</button>
          </div>
          {crashBy === 'marks' ? (
            <label className="field">
              Cover about <strong>{coverage}%</strong> of past-paper marks in each subject
              <input type="range" min={10} max={100} step={5} value={coverage} onChange={(e) => setCoverage(Number(e.target.value))} />
            </label>
          ) : (
            <div className="stack-sm">
              <div className="row wrap">
                {TIME_PRESETS.map((p) => {
                  const on = unit === p.limit.unit && amount === p.limit.amount
                  return (
                    <button
                      key={p.label} type="button" className={on ? 'day-chip on' : 'day-chip'} aria-pressed={on}
                      onClick={() => { setUnit(p.limit.unit); setAmountText(String(p.limit.amount)) }}
                    >{p.label}</button>
                  )
                })}
              </div>
              <div className="row wrap">
                <label className="inline-field">
                  Or time left
                  <input
                    className="num" type="number" inputMode="numeric" min={1} max={MAX_AMOUNT[unit]} value={amountText}
                    aria-invalid={amount === null} onChange={(e) => setAmountText(e.target.value)}
                  />
                </label>
                <select aria-label="Unit" value={unit} onChange={(e) => setUnit(e.target.value as CrashLimit['unit'])}>
                  <option value="hours">hours</option>
                  <option value="days">days</option>
                </select>
              </div>
              <small className="muted">
                {unit === 'hours'
                  ? 'Starts right now and runs back to back, even outside your usual study hours. We pick the most important topics that fit.'
                  : 'Uses your free hours today and the following days (your college hours stay blocked). We pick the most important topics that fit.'}
              </small>
              {badTime && <div className="alert" role="alert">Enter a whole number from 1 to {MAX_AMOUNT[unit]} {unit}.</div>}
            </div>
          )}
          {preview.data && preview.data.topics.length > 0 && (
            <p>
              <strong>{selected.length} topic{selected.length === 1 ? '' : 's'}</strong> · {formatMinutes(preview.data.selected_minutes)} of study
              <span className="muted"> — {selected.slice(0, 4).map((t) => t.title).join(', ')}{selected.length > 4 ? '…' : ''}</span>
            </p>
          )}
          {preview.data && preview.data.available_minutes !== null && (
            <small className="muted">
              {preview.data.available_minutes === 0
                ? 'No free study time in that window. Check your study hours in Setup, or try more days.'
                : `Your window has about ${formatMinutes(preview.data.available_minutes)} of study time.`}
            </small>
          )}
          {preview.data && preview.data.subjects_without_data.length > 0 && (
            <div className="alert alert-warn">
              {preview.data.topics.length === 0 ? 'No topic has a past-paper weight yet, so Crash mode has nothing to rank. ' : 'Some subjects have no past-paper weights and will be skipped. '}
              Open a subject and edit its topics to set the weight.
            </div>
          )}
        </div>
      )}

      {error && <div className="alert" role="alert">{error.message}</div>}
      <div className="row wrap">
        <button className="btn btn-primary" disabled={pending || badTime} onClick={run}>
          {generate.isPending ? 'Planning…' : hasPlan ? 'Re-generate plan' : 'Generate plan'}
        </button>
        <button className="btn" disabled={pending} onClick={runRebalance} title="Re-plan with the same settings as last time. Missed sessions get scheduled again.">
          {rebalance.isPending ? 'Rebalancing…' : 'Rebalance'}
        </button>
      </div>
    </section>
  )
}
