import { useState, type FormEvent } from 'react'
import { useCreateTopic, useDeleteUnit, useRenameUnit, useReorderTopics } from '../api/hooks'
import type { Unit } from '../api/types'
import { DIFFICULTY, formatMinutes } from '../lib/topics'
import { TopicRow } from './TopicRow'

interface Props { unit: Unit; subjectId: number; onMove?: (direction: -1 | 1) => void; canMoveUp?: boolean; canMoveDown?: boolean; moving?: boolean }

export function UnitCard({ unit, subjectId, onMove, canMoveUp = false, canMoveDown = false, moving = false }: Props) {
  const rename = useRenameUnit(subjectId)
  const removeUnit = useDeleteUnit(subjectId)
  const createTopic = useCreateTopic(subjectId)
  const reorder = useReorderTopics(subjectId)

  const [renaming, setRenaming] = useState(false)
  const [unitTitle, setUnitTitle] = useState(unit.title)
  const [title, setTitle] = useState('')
  const [minutes, setMinutes] = useState(45)
  const [difficulty, setDifficulty] = useState(2)

  const totalMinutes = unit.topics.reduce((sum, t) => sum + t.estimated_minutes, 0)

  function saveName(e: FormEvent) {
    e.preventDefault()
    rename.mutate({ id: unit.id, title: unitTitle.trim() }, { onSuccess: () => setRenaming(false) })
  }

  function moveTopic(index: number, direction: -1 | 1) {
    const ids = unit.topics.map((t) => t.id)
    ;[ids[index], ids[index + direction]] = [ids[index + direction], ids[index]]
    reorder.mutate({ unitId: unit.id, ids })
  }

  function addTopic(e: FormEvent) {
    e.preventDefault()
    createTopic.mutate(
      { unitId: unit.id, title: title.trim(), estimated_minutes: minutes, difficulty },
      { onSuccess: () => setTitle('') }, // keep minutes/difficulty: you often add several similar topics in a row
    )
  }

  return (
    <section className="card stack">
      <div className="row between">
        {renaming ? (
          <form className="row grow" onSubmit={saveName}>
            <input className="grow" value={unitTitle} onChange={(e) => setUnitTitle(e.target.value)} required maxLength={300} autoFocus aria-label="Unit title" />
            <button className="btn btn-primary btn-sm" disabled={rename.isPending}>Save</button>
            <button type="button" className="btn btn-ghost btn-sm" onClick={() => { setUnitTitle(unit.title); setRenaming(false) }}>Cancel</button>
          </form>
        ) : (
          <>
            <div className="unit-title">
              <span className="unit-no num-serif" aria-hidden="true">{String(unit.number).padStart(2, '0')}</span>
              <div>
                <h2><span className="sr-only">Unit {unit.number}: </span>{unit.title}</h2>
                <p className="muted">{unit.topics.length} topic{unit.topics.length === 1 ? '' : 's'} · {formatMinutes(totalMinutes)}</p>
              </div>
            </div>
            <div className="row">
              {onMove && (
                <span className="move-btns">
                  <button className="btn btn-ghost btn-sm" aria-label={`Move unit ${unit.number} up`} disabled={!canMoveUp || moving} onClick={() => onMove(-1)}>↑</button>
                  <button className="btn btn-ghost btn-sm" aria-label={`Move unit ${unit.number} down`} disabled={!canMoveDown || moving} onClick={() => onMove(1)}>↓</button>
                </span>
              )}
              <button className="btn btn-ghost btn-sm" onClick={() => setRenaming(true)}>Rename</button>
              <button
                className="btn btn-ghost btn-sm danger" disabled={removeUnit.isPending}
                onClick={() => { if (window.confirm(`Delete "${unit.title}" and its ${unit.topics.length} topics?`)) removeUnit.mutate(unit.id) }}
              >Delete unit</button>
            </div>
          </>
        )}
      </div>
      {rename.error && <div className="alert" role="alert">{rename.error.message}</div>}
      {removeUnit.error && <div className="alert" role="alert">{removeUnit.error.message}</div>}
      {reorder.error && <div className="alert" role="alert">{reorder.error.message}</div>}

      {unit.topics.length > 0 && (
        <ul className="plain-list">
          {unit.topics.map((t, i) => (
            <TopicRow
              key={t.id} topic={t} subjectId={subjectId}
              onMove={unit.topics.length > 1 ? (d) => moveTopic(i, d) : undefined}
              canMoveUp={i > 0} canMoveDown={i < unit.topics.length - 1} moving={reorder.isPending}
            />
          ))}
        </ul>
      )}

      <form className="form-grid add-topic" onSubmit={addTopic}>
        <label className="field grow">
          Add a topic
          <input value={title} onChange={(e) => setTitle(e.target.value)} required maxLength={300} placeholder="e.g. Binary search trees" />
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
        <button className="btn" disabled={createTopic.isPending}>Add</button>
      </form>
      {createTopic.error && <div className="alert" role="alert">{createTopic.error.message}</div>}
    </section>
  )
}
