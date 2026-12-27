import { Link } from 'react-router'
import { useAvailability, useSubjects } from '../api/hooks'
import { Icon } from '../components/Icon'
import { countdown, daysUntil, subjectColor, totalHours } from '../lib/time'

export function HomePage() {
  const availability = useAvailability()
  const subjects = useSubjects()

  if (availability.isPending || subjects.isPending) return <p className="muted">Loading…</p>
  const hasHours = (availability.data?.availability.length ?? 0) > 0
  const list = subjects.data ?? []
  const weekly = hasHours ? totalHours(availability.data!.availability) : 0

  return (
    <div className="stack">
      <header className="page-head">
        <div>
          <span className="eyebrow">Your courses</span>
          <h1>Subjects</h1>
        </div>
        <div className="row wrap">
          <span className="stat-chip">{list.length} subject{list.length === 1 ? '' : 's'}</span>
          {hasHours && <span className="stat-chip">{weekly.toFixed(0)} h/week to study</span>}
          <Link to="/setup" className="btn btn-sm">Edit setup</Link>
        </div>
      </header>

      {!(hasHours && list.length > 0) && (
        <div className="card banner stack">
          <h2>Finish setting up</h2>
          <p className="muted">{!hasHours ? 'Tell us when you can study' : 'Add your subjects'} so we can build your plan.</p>
          <div><Link to="/setup" className="btn btn-primary">Continue setup</Link></div>
        </div>
      )}

      <div className="subject-grid">
        {list.map((s) => {
          const left = s.exam_date ? daysUntil(s.exam_date) : null
          return (
            <Link key={s.id} to={`/subjects/${s.id}`} className="subject-card" style={{ '--c': subjectColor(s.id) } as React.CSSProperties}>
              <div>
                <span className="eyebrow">{s.code || 'Subject'}</span>
                <h3>{s.name}</h3>
              </div>
              <div className="row wrap">
                <span className="stat-chip">{s.credits} credit{s.credits > 1 ? 's' : ''}</span>
                {s.exam_date
                  ? <span className={left !== null && left >= 0 && left <= 14 ? 'stat-chip hot' : 'stat-chip'}>Exam {countdown(s.exam_date)}</span>
                  : <span className="stat-chip muted">No exam date</span>}
              </div>
              <span className="cta row">Open <Icon name="arrow" /></span>
            </Link>
          )
        })}
        <Link to="/setup" className="subject-card add">
          <span className="count-big num-serif">+</span>
          <strong>Add a subject</strong>
        </Link>
      </div>
    </div>
  )
}
