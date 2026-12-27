import { useState, type FormEvent } from 'react'
import { useDeleteTopic, useUpdateTopic } from '../api/hooks'
import type { Topic } from '../api/types'
import { DIFFICULTY, formatMinutes, formatWeight } from '../lib/topics'

interface Props { topic: Topic; subjectId: number; onMove?: (direction: -1 | 1) => void; canMoveUp?: boolean; canMoveDown?: boolean; moving?: boolean }

export function TopicRow({ topic, subjectId, onMove, canMoveUp = false, canMoveDown = false, moving = false }: Props) {
  const update = useUpdateTopic(subjectId)
  const remove = useDeleteTopic(subjectId)
  const [editing, setEditing] = useState(false)
  const [title, setTitle] = useState(topic.title)
  const [minutes, setMinutes] = useState(topic.estimated_minutes)
  const [difficulty, setDifficulty] = useState(topic.difficulty)
  // Kept as text so a half-typed decimal like "12." isn't mangled while typing.
  const [weightText, setWeightText] = useState(formatWeight(topic.pyq_score))
  const [weightError, setWeightError] = useState<string | null>(null)

  function save(e: FormEvent) {
    e.preventDefault()
    const patch: { id: number; title: string; estimated_minutes: number; difficulty: number; pyq_score?: number } = {
      id: topic.id, title: title.trim(), estimated_minutes: minutes, difficulty,
    }
    // Only send the weight if it was edited: the stored value can have more decimals than we display.
    if (weightText.trim() !== formatWeight(topic.pyq_score)) {
      const weight = Number(weightText.replace(',', '.'))
      if (weightText.trim() === '' || !Number.isFinite(weight) || weight < 0) return setWeightError('Enter a number like 12 or 12.5 (0 or more).')
      patch.pyq_score = weight
    }
    setWeightError(null)
    update.mutate(patch, { onSuccess: () => setEditing(false) })
  }

  function cancel() {
    setTitle(topic.title); setMinutes(topic.estimated_minutes); setDifficulty(topic.difficulty); setWeightText(formatWeight(topic.pyq_score)); setWeightError(null)
    update.reset()
    setEditing(false)
  }

  if (editing) {
    return (
      <li className="topic-edit">
        <form className="stack-sm" onSubmit={save}>
          <div className="form-grid">
            <label className="field grow">
              Topic
              <input value={title} onChange={(e) => setTitle(e.target.value)} required maxLength={300} />
            </label>
            <label className="field">
              Minutes
              <input className="num" type="number" min={10} max={480} step={5} value={minutes} onChange={(e) => setMinutes(Number(e.target.value))} required />
            </label>
            <label className="field">
              Difficulty
              <select value={difficulty} onChange={(e) => setDifficulty(Number(e.target.value))}>
                {[1, 2, 3].map((d) => <option key={d} value={d}>{DIFFICULTY[d]}</option>)}
              </select>
            </label>
            <label className="field" title="How often this topic appeared in past papers. Used by Crash mode.">
              Past-paper weight
              <input className="num" type="number" inputMode="decimal" min={0} step="any" value={weightText} onChange={(e) => setWeightText(e.target.value)} />
            </label>
          </div>
          <small className="muted">Past-paper weight is the share of past-paper marks this topic carries (higher = asked more). Uploading past papers calculates it for you and replaces any number typed here.</small>
          {weightError && <div className="alert" role="alert">{weightError}</div>}
          {update.error && <div className="alert" role="alert">{update.error.message}</div>}
          <div className="row">
            <button className="btn btn-primary btn-sm" disabled={update.isPending}>{update.isPending ? 'Saving…' : 'Save'}</button>
            <button type="button" className="btn btn-ghost btn-sm" onClick={cancel}>Cancel</button>
          </div>
        </form>
      </li>
    )
  }

  return (
    <li className="topic-row">
      {onMove && (
        <span className="move-btns">
          <button className="btn btn-ghost btn-sm" aria-label={`Move ${topic.title} up`} disabled={!canMoveUp || moving} onClick={() => onMove(-1)}>↑</button>
          <button className="btn btn-ghost btn-sm" aria-label={`Move ${topic.title} down`} disabled={!canMoveDown || moving} onClick={() => onMove(1)}>↓</button>
        </span>
      )}
      <span className="grow">{topic.title}</span>
      {topic.pyq_score > 0 && <span className="badge badge-star" title="Past-paper weight">★ {formatWeight(topic.pyq_score)}</span>}
      <span className={`badge badge-d${topic.difficulty}`}>{DIFFICULTY[topic.difficulty]}</span>
      <span className="muted nowrap">{formatMinutes(topic.estimated_minutes)}</span>
      <button className="btn btn-ghost btn-sm" onClick={() => setEditing(true)}>Edit</button>
      <button className="btn btn-ghost btn-sm" aria-label={`Delete ${topic.title}`} disabled={remove.isPending} onClick={() => remove.mutate(topic.id)}>✕</button>
    </li>
  )
}
