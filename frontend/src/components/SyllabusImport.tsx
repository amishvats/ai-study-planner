import { useRef, useState } from 'react'
import { AiQuota } from './AiQuota'
import { Icon } from './Icon'
import { useAiUsage, useExtractText, useImportSyllabus, usePreviewSyllabus } from '../api/hooks'
import type { ExtractedUnit } from '../api/types'
import { DIFFICULTY, formatMinutes } from '../lib/topics'

interface ReviewTopic { title: string; estimated_minutes: number; difficulty: number; keep: boolean }
interface ReviewUnit { title: string; topics: ReviewTopic[] }

export function SyllabusImport({ subjectId, startOpen }: { subjectId: number; startOpen: boolean }) {
  const extract = useExtractText(subjectId)
  const preview = usePreviewSyllabus(subjectId)
  const importer = useImportSyllabus(subjectId)
  const usage = useAiUsage().data
  const outOfAi = !!usage?.enabled && usage.remaining === 0
  const fileInput = useRef<HTMLInputElement>(null)

  const [open, setOpen] = useState(startOpen)
  const [text, setText] = useState('')
  const [review, setReview] = useState<ReviewUnit[] | null>(null)
  const [done, setDone] = useState<string | null>(null)

  const kept = review?.reduce((n, u) => n + u.topics.filter((t) => t.keep).length, 0) ?? 0
  const keptMinutes = review?.reduce((n, u) => n + u.topics.filter((t) => t.keep).reduce((m, t) => m + t.estimated_minutes, 0), 0) ?? 0
  const error = extract.error ?? preview.error ?? importer.error

  function onFile(file: File | undefined) {
    if (!file) return
    setDone(null)
    extract.mutate(file, { onSuccess: (r) => setText(r.text) })
    if (fileInput.current) fileInput.current.value = '' // allow choosing the same file again
  }

  function findTopics() {
    setDone(null)
    preview.mutate(text, {
      onSuccess: (r) => setReview(r.units.map((u) => ({ title: u.title, topics: u.topics.map((t) => ({ ...t, keep: true })) }))),
    })
  }

  const setTopic = (ui: number, ti: number, keep: boolean) =>
    setReview((cur) => cur && cur.map((u, i) => (i !== ui ? u : { ...u, topics: u.topics.map((t, j) => (j === ti ? { ...t, keep } : t)) })))
  const setUnit = (ui: number, keep: boolean) =>
    setReview((cur) => cur && cur.map((u, i) => (i !== ui ? u : { ...u, topics: u.topics.map((t) => ({ ...t, keep })) })))

  function doImport() {
    if (!review) return
    const units: ExtractedUnit[] = review
      .map((u) => ({ title: u.title, topics: u.topics.filter((t) => t.keep).map(({ title, estimated_minutes, difficulty }) => ({ title, estimated_minutes, difficulty })) }))
      .filter((u) => u.topics.length > 0)
    importer.mutate(units, {
      onSuccess: () => { setDone(`Imported ${kept} topics. Review and tweak them below.`); setReview(null); setText('') },
    })
  }

  if (!open) {
    return (
      <section className="card stack tool">
        <div>
          <h2><Icon name="sparkle" /> Import a syllabus</h2>
          <p className="muted">Upload the syllabus or paste its text. The AI finds the units and topics, and you check them before anything is saved.</p>
        </div>
        {done && <div className="alert alert-ok" role="status">{done}</div>}
        <div><button className="btn" onClick={() => setOpen(true)}>Import with AI</button></div>
      </section>
    )
  }

  return (
    <section className="card stack ai-card tool tool-open">
      <div className="row between">
        <h2><Icon name="sparkle" /> Import syllabus with AI</h2>
        {!startOpen && <button className="btn btn-ghost btn-sm" onClick={() => setOpen(false)} aria-label="Close">✕</button>}
      </div>

      {!review ? (
        <>
          <p className="muted">Upload the syllabus PDF or paste its text. The AI finds the units and topics, and you check them before anything is saved.</p>
          <div className="row wrap">
            <input ref={fileInput} type="file" accept=".pdf,.txt,application/pdf,text/plain" hidden onChange={(e) => onFile(e.target.files?.[0])} />
            <button type="button" className="btn" disabled={extract.isPending} onClick={() => fileInput.current?.click()}>
              {extract.isPending ? 'Reading file…' : 'Upload PDF or .txt'}
            </button>
            <span className="muted">or paste below</span>
          </div>
          <textarea rows={9} value={text} onChange={(e) => setText(e.target.value)} placeholder="Paste the syllabus text here…" aria-label="Syllabus text" />
          <small className="muted">
            {text.length.toLocaleString()} / 40,000 characters. Scanned PDFs (photos of pages) can't be read yet. The text is sent to an AI service, so don't include anything private.
          </small>
          {error && <div className="alert" role="alert">{error.message}</div>}
          {done && <div className="alert alert-ok">{done}</div>}
          <div className="row">
            <button className="btn btn-primary" disabled={preview.isPending || outOfAi || text.trim().length < 20 || text.length > 40000} onClick={findTopics}>
              {preview.isPending ? 'Reading your syllabus…' : 'Find topics'}
            </button>
            {preview.isPending ? <span className="muted">Free AI models can take up to a minute.</span> : <AiQuota />}
          </div>
        </>
      ) : (
        <>
          <p>The AI found <strong>{review.length} unit{review.length === 1 ? '' : 's'}</strong>. Untick anything that isn't a real topic, then import.</p>
          <div className="stack-sm">
            {review.map((u, ui) => {
              const all = u.topics.every((t) => t.keep)
              const some = u.topics.some((t) => t.keep)
              return (
                <div key={ui} className="review-unit">
                  <label className="review-unit-head">
                    <input type="checkbox" checked={all} ref={(el) => { if (el) el.indeterminate = some && !all }} onChange={(e) => setUnit(ui, e.target.checked)} />
                    <strong>{u.title}</strong>
                    <span className="muted">{u.topics.filter((t) => t.keep).length}/{u.topics.length}</span>
                  </label>
                  <ul className="plain-list review-topics">
                    {u.topics.map((t, ti) => (
                      <li key={ti}>
                        <label className={t.keep ? 'review-topic' : 'review-topic off'}>
                          <input type="checkbox" checked={t.keep} onChange={(e) => setTopic(ui, ti, e.target.checked)} />
                          <span className="grow">{t.title}</span>
                          <span className={`badge badge-d${t.difficulty}`}>{DIFFICULTY[t.difficulty]}</span>
                          <span className="muted nowrap">{formatMinutes(t.estimated_minutes)}</span>
                        </label>
                      </li>
                    ))}
                  </ul>
                </div>
              )
            })}
          </div>
          {error && <div className="alert" role="alert">{error.message}</div>}
          <div className="row wrap">
            <button className="btn btn-primary" disabled={importer.isPending || kept === 0} onClick={doImport}>
              {importer.isPending ? 'Importing…' : `Import ${kept} topic${kept === 1 ? '' : 's'} (${formatMinutes(keptMinutes)})`}
            </button>
            <button className="btn btn-ghost" onClick={() => { setReview(null); preview.reset(); importer.reset() }}>Back</button>
          </div>
        </>
      )}
    </section>
  )
}
