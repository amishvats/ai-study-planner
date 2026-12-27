import { Link, useParams } from 'react-router'
import { useReorderUnits, useSubject, useUnits } from '../api/hooks'
import { ApiError } from '../api/client'
import { AddUnitForm } from '../components/AddUnitForm'
import { EditSubject } from '../components/EditSubject'
import { PyqImport } from '../components/PyqImport'
import { SyllabusImport } from '../components/SyllabusImport'
import { UnitCard } from '../components/UnitCard'
import { formatMinutes } from '../lib/topics'
import { countdown, formatShortDate, subjectColor } from '../lib/time'

export function SubjectPage() {
  const { id } = useParams()
  const subjectId = Number(id)
  const subject = useSubject(Number.isInteger(subjectId) ? subjectId : 0)
  const units = useUnits(Number.isInteger(subjectId) ? subjectId : 0)
  const reorderUnits = useReorderUnits(Number.isInteger(subjectId) ? subjectId : 0)

  const notFound = !Number.isInteger(subjectId) || (subject.error instanceof ApiError && subject.error.status === 404)
  if (notFound) {
    return (
      <div className="card stack">
        <h2>Subject not found</h2>
        <div><Link to="/subjects" className="btn">Back to subjects</Link></div>
      </div>
    )
  }
  if (subject.isPending || units.isPending) return <p className="muted">Loading…</p>
  if (subject.error || units.error) return <div className="alert">{(subject.error ?? units.error)?.message}</div>

  const s = subject.data
  function moveUnit(index: number, direction: -1 | 1) {
    const ids = units.data!.map((u) => u.id)
    ;[ids[index], ids[index + direction]] = [ids[index + direction], ids[index]]
    reorderUnits.mutate(ids)
  }
  const topicCount = units.data.reduce((n, u) => n + u.topics.length, 0)
  const minutes = units.data.reduce((n, u) => n + u.topics.reduce((m, t) => m + t.estimated_minutes, 0), 0)

  return (
    <div className="stack">
      <Link to="/subjects" className="link-btn back">← All subjects</Link>

      <header className="subject-hero" style={{ '--c': subjectColor(s.id) } as React.CSSProperties}>
        <div>
          <span className="eyebrow">{s.code || 'Subject'}</span>
          <h1>{s.name}</h1>
          <div className="row wrap">
            <span className="stat-chip">{s.credits} credit{s.credits > 1 ? 's' : ''}</span>
            {s.exam_date && <span className="stat-chip hot">Exam {countdown(s.exam_date)} · {formatShortDate(s.exam_date)}</span>}
            <span className="stat-chip">{units.data.length} unit{units.data.length === 1 ? '' : 's'} · {topicCount} topic{topicCount === 1 ? '' : 's'}</span>
            <span className="stat-chip">{formatMinutes(minutes)} of study</span>
          </div>
        </div>
        <EditSubject subject={s} />
      </header>

      <div className="tools">
        <SyllabusImport subjectId={s.id} startOpen={units.data.length === 0} />
        {topicCount > 0 && <PyqImport subjectId={s.id} units={units.data} />}
      </div>

      {reorderUnits.error && <div className="alert" role="alert">{reorderUnits.error.message}</div>}
      {units.data.map((u, i) => (
        <UnitCard
          key={u.id} unit={u} subjectId={s.id}
          onMove={units.data.length > 1 ? (d) => moveUnit(i, d) : undefined}
          canMoveUp={i > 0} canMoveDown={i < units.data.length - 1} moving={reorderUnits.isPending}
        />
      ))}
      <AddUnitForm subjectId={s.id} />
    </div>
  )
}
