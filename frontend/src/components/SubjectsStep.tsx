import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { useCreateSubject, useDeleteSubject, useSubjects } from '../api/hooks'
import { subjectColor, todayLocal } from '../lib/time'

export function SubjectsStep() {
  const subjects = useSubjects()
  const create = useCreateSubject()
  const remove = useDeleteSubject()
  const [name, setName] = useState('')
  const [credits, setCredits] = useState(3)
  const [examDate, setExamDate] = useState('')
  const [today] = useState(todayLocal) // computed once, not on every render

  function onSubmit(e: FormEvent) {
    e.preventDefault()
    create.mutate(
      { name: name.trim(), credits, exam_date: examDate || null },
      { onSuccess: () => { setName(''); setExamDate('') } },
    )
  }

  return (
    <div className="stack">
      <form className="stack-sm" onSubmit={onSubmit}>
        <div className="form-grid">
          <label className="field grow">
            Subject name
            <input value={name} onChange={(e) => setName(e.target.value)} required maxLength={200} placeholder="e.g. Data Structures" />
          </label>
          <label className="field">
            Credits
            <select value={credits} onChange={(e) => setCredits(Number(e.target.value))}>
              {[1, 2, 3, 4].map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </label>
          <label className="field">
            Exam date <small className="muted">(optional)</small>
            <input type="date" value={examDate} min={today} onChange={(e) => setExamDate(e.target.value)} />
          </label>
        </div>
        <p className="muted">More credits means more study time. Don't know the exam date yet? Leave it empty — you can set a "study until" date later.</p>
        {create.error && <div className="alert" role="alert">{create.error.message}</div>}
        <div><button className="btn" disabled={create.isPending}>{create.isPending ? 'Adding…' : 'Add subject'}</button></div>
      </form>

      {subjects.isPending && <p className="muted">Loading…</p>}
      {subjects.error && <div className="alert">{subjects.error.message}</div>}
      {subjects.data?.length === 0 && <p className="muted">No subjects yet.</p>}
      <ul className="plain-list">
        {subjects.data?.map((s) => (
          <li key={s.id} className="list-item">
            <span className="dot" style={{ background: subjectColor(s.id) }} />
            <div className="grow">
              <Link to={`/subjects/${s.id}`} className="item-link"><strong>{s.name}</strong></Link>
              <div className="muted">{s.credits} credit{s.credits > 1 ? 's' : ''}{s.exam_date ? ` · exam ${s.exam_date}` : ' · no exam date'}</div>
            </div>
            <button
              type="button" className="btn btn-ghost" disabled={remove.isPending}
              onClick={() => { if (window.confirm(`Delete "${s.name}" and everything in it?`)) remove.mutate(s.id) }}
            >Delete</button>
          </li>
        ))}
      </ul>
      {remove.error && <div className="alert">{remove.error.message}</div>}
    </div>
  )
}
