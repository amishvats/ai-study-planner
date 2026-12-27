import { useRef, useState } from 'react'
import { useAiUsage, useDeletePyq, useExtractText, useImportPyq, usePreviewPyq, usePyqPapers } from '../api/hooks'
import type { Unit } from '../api/types'
import { AiQuota } from './AiQuota'
import { Icon } from './Icon'

interface ReviewQuestion { question: string; marks: number; topic_id: number; keep: boolean }

export function PyqImport({ subjectId, units }: { subjectId: number; units: Unit[] }) {
  const papers = usePyqPapers(subjectId)
  const extract = useExtractText(subjectId) // same text-extraction endpoint as the syllabus import
  const preview = usePreviewPyq(subjectId)
  const importer = useImportPyq(subjectId)
  const remove = useDeletePyq(subjectId)
  const usage = useAiUsage().data
  const outOfAi = !!usage?.enabled && usage.remaining === 0
  const fileInput = useRef<HTMLInputElement>(null)

  const [open, setOpen] = useState(false)
  const [text, setText] = useState('')
  const [fileName, setFileName] = useState('')
  const [year, setYear] = useState('')
  const [review, setReview] = useState<ReviewQuestion[] | null>(null)
  const [done, setDone] = useState<string | null>(null)

  const matched = review?.filter((q) => q.keep && q.topic_id > 0).length ?? 0
  const needsTopic = review?.filter((q) => q.topic_id === 0).length ?? 0
  const error = extract.error ?? preview.error ?? importer.error ?? remove.error

  function onFile(file: File | undefined) {
    if (!file) return
    setDone(null)
    setFileName(file.name)
    extract.mutate(file, { onSuccess: (r) => setText(r.text) })
    if (fileInput.current) fileInput.current.value = ''
  }

  function findMatches() {
    setDone(null)
    preview.mutate(text, { onSuccess: (r) => setReview(r.questions.map((q) => ({ question: q.question, marks: q.marks, topic_id: q.topic_id, keep: q.topic_id > 0 }))) })
  }

  const update = (i: number, patch: Partial<ReviewQuestion>) => setReview((cur) => cur && cur.map((q, j) => (j === i ? { ...q, ...patch } : q)))

  function doImport() {
    if (!review) return
    const questions = review.filter((q) => q.keep && q.topic_id > 0).map((q) => ({ question: q.question, marks: q.marks || null, topic_id: q.topic_id }))
    importer.mutate(
      { filename: fileName || 'Pasted text', year: year ? Number(year) : null, questions },
      { onSuccess: () => { setDone(`Saved ${questions.length} questions. Topic weights are updated.`); setReview(null); setText(''); setFileName(''); setYear(''); setOpen(false) } },
    )
  }

  return (
    <section className={open ? 'card stack tool tool-open' : 'card stack tool'}>
      <div className="row between wrap">
        <div>
          <h2><Icon name="file" /> Past papers</h2>
          <p className="muted">Upload old exam papers and we work out which topics come up most. Crash mode uses this.</p>
        </div>
        {!open && <button className="btn" onClick={() => { setOpen(true); setDone(null) }}>Add a past paper</button>}
      </div>

      {done && !open && <div className="alert alert-ok">{done}</div>}
      {papers.data && papers.data.length > 0 && (
        <ul className="plain-list">
          {papers.data.map((p) => (
            <li key={p.id} className="list-item">
              <div className="grow">
                <strong>{p.filename}</strong>
                <div className="muted">{p.year ? `${p.year} · ` : ''}{p.questions} question{p.questions === 1 ? '' : 's'} matched</div>
              </div>
              <button
                className="btn btn-ghost btn-sm danger" disabled={remove.isPending}
                onClick={() => { if (window.confirm(`Remove "${p.filename}"? Topic weights will be recalculated without it.`)) remove.mutate(p.id) }}
              >Remove</button>
            </li>
          ))}
        </ul>
      )}
      {!open && error && <div className="alert" role="alert">{error.message}</div>}

      {open && !review && (
        <>
          <div className="row wrap">
            <input ref={fileInput} type="file" accept=".pdf,.txt,application/pdf,text/plain" hidden onChange={(e) => onFile(e.target.files?.[0])} />
            <button type="button" className="btn" disabled={extract.isPending} onClick={() => fileInput.current?.click()}>
              {extract.isPending ? 'Reading file…' : 'Upload PDF or .txt'}
            </button>
            {fileName && <span className="muted">{fileName}</span>}
            <label className="inline-field">Exam year <small className="muted">(optional)</small>
              <input className="num" type="number" min={1990} max={2100} value={year} onChange={(e) => setYear(e.target.value)} placeholder="2023" />
            </label>
          </div>
          <textarea rows={8} value={text} onChange={(e) => setText(e.target.value)} placeholder="…or paste the question paper text here" aria-label="Question paper text" />
          <small className="muted">{text.length.toLocaleString()} / 40,000 characters. Scanned papers (photos) can't be read yet.</small>
          {error && <div className="alert" role="alert">{error.message}</div>}
          <div className="row wrap">
            <button className="btn btn-primary" disabled={preview.isPending || outOfAi || text.trim().length < 20 || text.length > 40000} onClick={findMatches}>
              {preview.isPending ? 'Matching questions…' : 'Match questions to topics'}
            </button>
            <button className="btn btn-ghost" onClick={() => { setOpen(false); preview.reset(); extract.reset() }}>Cancel</button>
            {preview.isPending ? <span className="muted">Free AI models can take up to a minute.</span> : <AiQuota />}
          </div>
        </>
      )}

      {open && review && (
        <>
          <p>
            Found <strong>{review.length} question{review.length === 1 ? '' : 's'}</strong>.
            {needsTopic > 0 && <> <strong>{needsTopic}</strong> didn't match a topic — pick one from the list, or leave them out.</>}
            {' '}Fix any wrong match, untick what you don't want, then save.
          </p>
          <ul className="plain-list">
            {review.map((q, i) => (
              <li key={i} className={q.topic_id === 0 && !q.keep ? 'pyq-row unmatched' : 'pyq-row'}>
                <input
                  type="checkbox" checked={q.keep && q.topic_id > 0} disabled={q.topic_id === 0}
                  aria-label={`Include question ${i + 1}`} onChange={(e) => update(i, { keep: e.target.checked })}
                />
                <div className="grow">
                  <div>{q.question}</div>
                  <select
                    aria-label={`Topic for question ${i + 1}`} value={q.topic_id}
                    onChange={(e) => { const id = Number(e.target.value); update(i, { topic_id: id, keep: id > 0 }) }}
                  >
                    <option value={0}>— no topic —</option>
                    {units.map((u) => (
                      <optgroup key={u.id} label={`Unit ${u.number}: ${u.title}`}>
                        {u.topics.map((t) => <option key={t.id} value={t.id}>{t.title}</option>)}
                      </optgroup>
                    ))}
                  </select>
                </div>
                {q.marks > 0 && <span className="badge badge-star">{q.marks} marks</span>}
              </li>
            ))}
          </ul>
          {error && <div className="alert" role="alert">{error.message}</div>}
          <div className="row wrap">
            <button className="btn btn-primary" disabled={importer.isPending || matched === 0} onClick={doImport}>
              {importer.isPending ? 'Saving…' : `Save ${matched} question${matched === 1 ? '' : 's'}`}
            </button>
            <button className="btn btn-ghost" onClick={() => { setReview(null); preview.reset(); importer.reset() }}>Back</button>
          </div>
        </>
      )}
    </section>
  )
}
