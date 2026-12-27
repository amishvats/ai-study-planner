import { useState, type FormEvent } from 'react'
import { useUpdateSubject } from '../api/hooks'
import type { Subject, SubjectPatch } from '../api/types'
import { todayLocal } from '../lib/time'

export function EditSubject({ subject }: { subject: Subject }) {
  const update = useUpdateSubject(subject.id)
  const [open, setOpen] = useState(false)
  const [name, setName] = useState(subject.name)
  const [code, setCode] = useState(subject.code ?? '')
  const [credits, setCredits] = useState(subject.credits)
  const [examDate, setExamDate] = useState(subject.exam_date ?? '')
  const [today] = useState(todayLocal)
  const [note, setNote] = useState<string | null>(null)

  function start() {
    // Re-seed from the latest saved values each time the form opens.
    setName(subject.name); setCode(subject.code ?? ''); setCredits(subject.credits); setExamDate(subject.exam_date ?? '')
    setNote(null); update.reset(); setOpen(true)
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault()
    // Send only what changed: an unchanged exam date that has since passed would otherwise be rejected.
    const patch: SubjectPatch = {}
    if (name.trim() !== subject.name) patch.name = name.trim()
    if ((code.trim() || null) !== subject.code) patch.code = code.trim() || null
    if (credits !== subject.credits) patch.credits = credits
    if ((examDate || null) !== subject.exam_date) patch.exam_date = examDate || null
    if (Object.keys(patch).length === 0) { setOpen(false); return }
    update.mutate(patch, {
      onSuccess: () => {
        setOpen(false)
        setNote(patch.credits !== undefined || patch.exam_date !== undefined
          ? 'Saved. Regenerate your plan on the Today page so it uses the new credits or exam date.'
          : 'Saved.')
      },
    })
  }

  if (!open) {
    return (
      <div className="row wrap">
        <button className="btn btn-sm" onClick={start}>Edit details</button>
        {note && <span className="muted" role="status">{note}</span>}
      </div>
    )
  }

  return (
    <form className="card stack-sm" onSubmit={onSubmit}>
      <div className="form-grid">
        <label className="field grow">
          Subject name
          <input value={name} onChange={(e) => setName(e.target.value)} required maxLength={200} />
        </label>
        <label className="field">
          Code <small className="muted">(optional)</small>
          <input value={code} onChange={(e) => setCode(e.target.value)} maxLength={50} />
        </label>
        <label className="field">
          Credits
          <select value={credits} onChange={(e) => setCredits(Number(e.target.value))}>
            {[1, 2, 3, 4].map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        </label>
        <label className="field">
          Exam date <small className="muted">(optional)</small>
          <input type="date" value={examDate} min={examDate && examDate < today ? examDate : today} onChange={(e) => setExamDate(e.target.value)} />
        </label>
      </div>
      {update.error && <div className="alert" role="alert">{update.error.message}</div>}
      <div className="row">
        <button className="btn btn-primary" disabled={update.isPending}>{update.isPending ? 'Saving…' : 'Save'}</button>
        <button type="button" className="btn btn-ghost" onClick={() => setOpen(false)}>Cancel</button>
      </div>
    </form>
  )
}
