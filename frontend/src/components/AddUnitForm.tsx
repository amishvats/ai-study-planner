import { useState, type FormEvent } from 'react'
import { useCreateUnit } from '../api/hooks'
import { parseTopicLines } from '../lib/topics'

export function AddUnitForm({ subjectId }: { subjectId: number }) {
  const create = useCreateUnit(subjectId)
  const [title, setTitle] = useState('')
  const [text, setText] = useState('')
  const count = parseTopicLines(text).length

  function onSubmit(e: FormEvent) {
    e.preventDefault()
    create.mutate({ title: title.trim(), topics: parseTopicLines(text) }, { onSuccess: () => { setTitle(''); setText('') } })
  }

  return (
    <form className="card stack" onSubmit={onSubmit}>
      <h2>Add a unit</h2>
      <label className="field">
        Unit title
        <input value={title} onChange={(e) => setTitle(e.target.value)} required maxLength={300} placeholder="e.g. Trees and graphs" />
      </label>
      <label className="field">
        Topics <small className="muted">(optional — paste them here, one per line)</small>
        <textarea rows={5} value={text} onChange={(e) => setText(e.target.value)} placeholder={'Binary trees\nTree traversals\nGraph representation'} />
      </label>
      <p className="muted">
        Each topic starts at 45 minutes, Medium difficulty. You can change both afterwards.
        {count > 0 && <strong> {count} topic{count === 1 ? '' : 's'} will be added.</strong>}
      </p>
      {create.error && <div className="alert" role="alert">{create.error.message}</div>}
      <div><button className="btn btn-primary" disabled={create.isPending}>{create.isPending ? 'Adding…' : 'Add unit'}</button></div>
    </form>
  )
}
